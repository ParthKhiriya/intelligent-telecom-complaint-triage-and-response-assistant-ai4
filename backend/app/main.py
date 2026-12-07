# Owner: M1 (Platform)
"""FastAPI application factory. Run (from backend/):  uvicorn app.main:app --reload"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg_pool import PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import routes_auth, routes_complaints, routes_decisions, routes_health, routes_metrics
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.logging import request_id_var, setup_logging

log = logging.getLogger(__name__)
API_PREFIX = "/api/v1"


def _error(status: int, code: str, message: str, details: list | None = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details or []}})


def create_app(settings: Settings | None = None, services=None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Build the heavy objects (model, embedder, knowledge base) once at startup, not on the first request.
        # Tests that do not enter the app context (plain TestClient) skip this and may pass services themselves.
        if app.state.services is None:
            from app.core.container import build_services
            app.state.services = build_services(settings)
        yield

    app = FastAPI(title="TriageAssist", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.services = services

    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        # Reject oversized bodies early (NFR: protect the classifier and the DB from huge payloads).
        length = request.headers.get("content-length")
        if length and length.isdigit() and int(length) > settings.max_body_bytes:
            return _error(413, "PAYLOAD_TOO_LARGE", f"Body larger than {settings.max_body_bytes} bytes.")
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        token = request_id_var.set(rid)
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        if exc.status_code >= 500:
            log.error("app error %s: %s", exc.code, exc.message)
        return JSONResponse(status_code=exc.status_code, content=exc.to_body())

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e["loc"] if p != "body"), "issue": e["msg"]} for e in exc.errors()]
        return _error(422, "VALIDATION_FAILED", "Request body is invalid.", details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http(_: Request, exc: StarletteHTTPException):
        # unknown route (404) or wrong method (405): same error shape as every other failure
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return _error(exc.status_code, code, str(exc.detail))

    @app.exception_handler(psycopg.OperationalError)
    async def handle_db_down(_: Request, exc: Exception):
        log.error("database unavailable: %s", type(exc).__name__)
        return _error(503, "DEPENDENCY_UNAVAILABLE", "The database is temporarily unavailable. Please retry.")

    @app.exception_handler(PoolTimeout)
    async def handle_pool_timeout(_: Request, exc: Exception):
        log.error("database pool exhausted or database down")
        return _error(503, "DEPENDENCY_UNAVAILABLE", "The database is temporarily unavailable. Please retry.")

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception):
        log.exception("unhandled error")  # full trace in the log, nothing internal in the response
        return _error(500, "INTERNAL_ERROR", "Something went wrong.")

    app.include_router(routes_health.router, prefix=API_PREFIX)
    app.include_router(routes_auth.router, prefix=API_PREFIX)
    app.include_router(routes_complaints.router, prefix=API_PREFIX)
    app.include_router(routes_decisions.router, prefix=API_PREFIX)
    app.include_router(routes_metrics.router, prefix=API_PREFIX)
    log.info("app created (storage=%s, llm=%s)", settings.storage, settings.llm_provider)
    return app


def get_app() -> FastAPI:  # pragma: no cover  (uvicorn app.main:app uses the lazy 'app' below)
    return create_app()


def __getattr__(name: str):
    """Lets `uvicorn app.main:app` work without building an app at import time (tests import this module)."""
    if name == "app":
        globals()["app"] = create_app()  # cache: uvicorn asks for the attribute more than once
        return globals()["app"]
    raise AttributeError(name)
