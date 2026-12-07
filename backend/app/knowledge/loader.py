# Owner: M4 (Safety)
"""Loads the approved knowledge base files (data/kb/*.json) into KnowledgeItem objects.
Used by the seed script and by the container at startup (it lives under app/ so the app never imports from scripts/)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from app.domain.enums import Category, KnowledgeType, Service
from app.domain.models import KnowledgeItem

KB_FILES = ("faqs.json", "bulletins.json", "resolved.json")


def item_text(item: KnowledgeItem) -> str:
    """The text that is embedded for an item: title plus body (the title carries the topic words)."""
    return f"{item.title}. {item.body}"


def load_knowledge(kb_dir: Path, embedder=None) -> list[KnowledgeItem]:
    raw = [i for name in KB_FILES for i in json.loads((kb_dir / name).read_text(encoding="utf-8"))["items"]]
    items = [KnowledgeItem(
        id=i["id"], type=KnowledgeType(i["type"]), title=i["title"], body=i["body"],
        category=Category(i["category"]) if i["category"] else None, service=Service(i["service"]) if i["service"] else None,
        location_norm=i["location_norm"], valid_from=datetime.fromisoformat(i["valid_from"]) if i["valid_from"] else None,
        valid_to=datetime.fromisoformat(i["valid_to"]) if i["valid_to"] else None, approved=i["approved"]) for i in raw]
    if embedder is not None:
        for item, vector in zip(items, embedder.embed([item_text(i) for i in items])):
            item.embedding = vector.tolist()
    return items
