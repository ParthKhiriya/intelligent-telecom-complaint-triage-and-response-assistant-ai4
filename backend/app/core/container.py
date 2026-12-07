# Owner: M1 (Platform)
"""Factory / dependency-injection root: reads Settings and builds the concrete classes.
Swap point: "use technology B" = write one class + change one value in .env (or one line below)."""
from __future__ import annotations

import dataclasses
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from app.core.config import Settings
from app.knowledge.loader import item_text, load_knowledge
from app.llm.base import LLMProvider
from app.llm.template_provider import TemplateProvider
from app.repositories.base import UnitOfWorkFactory
from app.triage.service import TriageService

log = logging.getLogger(__name__)
BACKEND_DIR = Path(__file__).resolve().parents[2]  # so relative settings (data, models) work from any working directory


def _path(relative: str) -> Path:
    p = Path(relative)
    return p if p.is_absolute() else BACKEND_DIR / p


def build_uow_factory(settings: Settings) -> UnitOfWorkFactory:
    """STORAGE=memory (no database) or STORAGE=postgres (DATABASE_URL). Imports are lazy so the memory mode never
    needs a database driver to be configured."""
    if settings.storage == "postgres":
        from app.repositories.postgres.uow import make_postgres_uow_factory
        return make_postgres_uow_factory(settings.database_url, settings.db_pool_size)
    from app.repositories.memory.store import make_memory_uow_factory
    return make_memory_uow_factory()


def build_llm_provider(settings: Settings) -> LLMProvider:
    """LLM_PROVIDER=template (default, offline) | openrouter | gemini. Online providers fall back to the template
    inside ResponseDrafter, so a missing key or no internet never breaks triage."""
    if settings.llm_provider == "openrouter":
        from app.llm.openrouter_provider import OpenRouterProvider
        return OpenRouterProvider(api_key=settings.openrouter_api_key, model=settings.llm_model)
    if settings.llm_provider == "gemini":
        from app.llm.gemini_provider import GeminiProvider
        return GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)
    return TemplateProvider()


def _training_corpus(data_dir: Path) -> list[str]:
    path = data_dir / "complaints_labelled.jsonl"
    if not path.exists():
        return []
    return [json.loads(line)["text"] for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _load_classifier(settings: Settings):
    """Use the saved model; if there is none, train one from the generated dataset (a few seconds) and save it."""
    from app.triage.classifier import CategoryClassifier
    model_path = _path(settings.models_dir) / "classifier.joblib"
    if model_path.exists():
        return CategoryClassifier.load(str(model_path), settings)
    from app.ml.train_classifier import train_and_save
    data_file = _path(settings.data_dir) / "complaints_labelled.jsonl"
    if not data_file.exists():
        raise RuntimeError("No classifier model and no dataset: run  python -m scripts.generate_dataset  then  "
                           "python -m app.ml.train_classifier")
    log.warning("no saved classifier; training one from %s", data_file)
    clf, summary = train_and_save(data_file, _path(settings.models_dir))
    log.info("trained classifier: %s", summary)
    return clf


@dataclass
class Services:
    """Everything the routes need, built once at startup. Later steps add cases (decisions) and metrics."""
    settings: Settings
    uow_factory: UnitOfWorkFactory
    triage: TriageService
    embedder: object
    cases: object = None
    metrics: object = None
    guardrail: object = None


def _ensure_demo_agent(settings: Settings, uow_factory: UnitOfWorkFactory) -> None:
    """With AUTH_ENABLED=false decisions are attributed to a fixed demo agent; decisions.agent_id is a foreign key, so it must exist."""
    if settings.auth_enabled:
        return
    from app.api.deps import DEMO_AGENT_ID
    from app.domain.enums import Role
    from app.domain.models import Agent
    with uow_factory() as uow:
        if uow.agents.get(DEMO_AGENT_ID) is None:
            uow.agents.add(Agent(id=DEMO_AGENT_ID, email="demo@demo.local", password_hash="!", role=Role.SUPERVISOR))
            uow.commit()


def build_services(settings: Settings) -> Services:
    from app.cases.metrics import MetricsService
    from app.cases.service import CaseService
    from app.ml.embedder import build_embedder
    from app.triage.actions import ActionRecommender
    from app.triage.drafting import ResponseDrafter
    from app.triage.guardrail import GuardrailChecker
    from app.triage.linking import DuplicateDetector, IncidentService
    from app.triage.masking import PiiMasker
    from app.triage.policy import ConfidencePolicy
    from app.triage.retrieval import EvidenceRetriever

    uow_factory = build_uow_factory(settings)
    kb_items = load_knowledge(_path(settings.data_dir) / "kb")
    # TF-IDF must be fitted on text before use; fit on the knowledge base plus the training complaints so the
    # vocabulary covers both what customers say and what the articles say.
    corpus = [item_text(i) for i in kb_items] + _training_corpus(_path(settings.data_dir))
    embedder = build_embedder(settings.embedder, corpus, cache_dir=str(_path(settings.models_dir)))
    for item, vec in zip(kb_items, embedder.embed([item_text(i) for i in kb_items])):
        item.embedding = vec.tolist()
    with uow_factory() as uow:  # persist the articles so case_evidence rows can reference them (foreign key)
        uow.knowledge.upsert_many([dataclasses.replace(i, embedding=None) for i in kb_items])
        uow.commit()

    triage = TriageService(
        settings=settings, uow_factory=uow_factory, masker=PiiMasker(), embedder=embedder,
        classifier=_load_classifier(settings), link_detector=DuplicateDetector(settings), incident_planner=IncidentService(settings),
        retriever=EvidenceRetriever(settings, kb_items), policy=ConfidencePolicy(settings),
        recommender=ActionRecommender(settings),
        drafter=ResponseDrafter(settings, build_llm_provider(settings), TemplateProvider(), GuardrailChecker()))
    log.info("services built (storage=%s, embedder=%s, llm=%s)", settings.storage, embedder.name, settings.llm_provider)
    _ensure_demo_agent(settings, uow_factory)
    return Services(settings=settings, uow_factory=uow_factory, triage=triage, embedder=embedder,
                    cases=CaseService(uow_factory, settings), metrics=MetricsService(uow_factory, settings),
                    guardrail=GuardrailChecker())
