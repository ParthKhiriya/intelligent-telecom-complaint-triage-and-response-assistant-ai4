# Owner: M1 (Platform)
"""Keeps the team split honest: every Python file declares its owner on line 1, and it matches tools/ownership.json."""
import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "tools"))

pytest.importorskip("ownership", reason="tools/ folder not present (member export)")
import ownership  # noqa: E402

HEADER = re.compile(r"^# Owner: (M[1-4]) \(")


def _python_files():
    return [f for f in ownership.all_files() if f.startswith("backend/") and f.endswith(".py")]


def test_every_python_file_has_an_owner_header_that_matches_the_manifest():
    manifest = ownership.load_manifest()
    problems = []
    for rel in _python_files():
        first = (REPO / rel).read_text(encoding="utf-8").splitlines()[:1]
        m = HEADER.match(first[0]) if first else None
        expected = ownership.owner_of(rel, manifest)
        if not m:
            problems.append(f"{rel}: first line must be '# Owner: Mx (...)'")
        elif m.group(1) != expected:
            problems.append(f"{rel}: header says {m.group(1)} but ownership.json says {expected}")
    assert not problems, "\n".join(problems)


def test_every_backend_file_has_exactly_one_owner():
    manifest = ownership.load_manifest()
    unowned = [f for f in ownership.all_files() if f.startswith("backend/") and ownership.owner_of(f, manifest) is None]
    assert not unowned, f"unowned files: {unowned}"


def test_each_member_has_files_and_a_test_folder():
    manifest = ownership.load_manifest()
    for member, spec in manifest["members"].items():
        owned, _ = ownership.files_for(member, manifest)
        assert owned, f"{member} owns nothing"
        assert (REPO / "backend" / spec["tests"]).is_dir()
