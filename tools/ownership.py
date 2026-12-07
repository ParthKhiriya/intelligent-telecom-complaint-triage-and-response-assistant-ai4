# Owner: M1 (Platform)
"""Helpers shared by export_member.py and the ownership test. Standard library only."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", "export", "logs", "reports", "models", "dist", "build", ".claude",
             "claude-project", "study", "models", "reports_tmp"}


def load_manifest() -> dict:
    return json.loads((Path(__file__).parent / "ownership.json").read_text(encoding="utf-8"))


def _regex(pattern: str) -> re.Pattern:
    out, i = "", 0
    while i < len(pattern):
        if pattern.startswith("**", i):
            out += ".*"; i += 2
        elif pattern[i] == "*":
            out += "[^/]*"; i += 1
        else:
            out += re.escape(pattern[i]); i += 1
    return re.compile("^" + out + "$")


def all_files(root: Path = REPO) -> list[str]:
    """Repo-relative posix paths of project files (skips virtualenvs, caches, private folders)."""
    found = []
    for p in root.rglob("*"):
        if p.is_file() and not (set(p.relative_to(root).parts) & SKIP_DIRS) and not p.name.endswith(".pyc") and p.name != ".env":  # .env holds real secrets: never listed, never exported
            found.append(p.relative_to(root).as_posix())
    return sorted(found)


def owner_of(rel_path: str, manifest: dict | None = None) -> str | None:
    """Most specific (longest) matching pattern wins. None when no member owns the file."""
    manifest = manifest or load_manifest()
    best, best_len = None, -1
    for member, spec in manifest["members"].items():
        for pattern in spec["own"]:
            if _regex(pattern).match(rel_path) and len(pattern) > best_len:
                best, best_len = member, len(pattern)
    return best


def is_shared(rel_path: str, manifest: dict | None = None) -> bool:
    manifest = manifest or load_manifest()
    return any(_regex(p).match(rel_path) for p in manifest["shared"])


def files_for(member: str, manifest: dict | None = None) -> tuple[list[str], list[str]]:
    """(owned files, shared read-only files) for one member."""
    manifest = manifest or load_manifest()
    files = all_files()
    owned = [f for f in files if owner_of(f, manifest) == member]
    shared = [f for f in files if is_shared(f, manifest) and f not in owned]
    return owned, shared
