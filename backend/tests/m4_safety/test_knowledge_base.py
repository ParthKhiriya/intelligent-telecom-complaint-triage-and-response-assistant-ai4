# Owner: M4 (Safety)
"""The real knowledge base files in data/kb are well formed (the seed script loads them in Step 1/2)."""
import json
from pathlib import Path

import pytest

from app.domain.enums import Category, KnowledgeType, Service

KB_DIR = Path(__file__).resolve().parents[2] / "data" / "kb"
FILES = ["faqs.json", "bulletins.json", "resolved.json"]


def _items():
    return [item for name in FILES for item in json.loads((KB_DIR / name).read_text(encoding="utf-8"))["items"]]


def test_ids_are_unique_and_follow_the_citation_style():
    ids = [i["id"] for i in _items()]
    assert len(ids) == len(set(ids)) >= 15
    assert all(i.startswith(("FAQ-", "BUL-", "RES-")) for i in ids)


@pytest.mark.parametrize("item", _items(), ids=lambda i: i["id"])
def test_each_item_has_valid_enums_and_text(item):
    KnowledgeType(item["type"])
    assert item["category"] is None or Category(item["category"])
    assert item["service"] is None or Service(item["service"])
    assert len(item["title"]) > 5 and len(item["body"]) > 40


def test_every_category_has_at_least_one_faq():
    covered = {i["category"] for i in _items() if i["type"] == "faq"}
    assert {c.value for c in Category if c != Category.OTHER} <= covered


def test_bulletins_have_a_validity_window_and_a_location():
    for i in _items():
        if i["type"] == "outage_bulletin":
            assert i["valid_from"] and i["valid_to"] and i["location_norm"], i["id"]


def test_no_kb_text_promises_money_or_a_time():
    banned = ("will be refunded", "within 24", "guaranteed")
    assert not [i["id"] for i in _items() if any(b in i["body"].lower() for b in banned)]
