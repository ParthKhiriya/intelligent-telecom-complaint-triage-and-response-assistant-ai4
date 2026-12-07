# Owner: M1 (Platform)
"""Package one member's files so the Leader can send them (zip).

    python tools/export_member.py --table            # every file and its owner (use this after each build step)
    python tools/export_member.py M3                 # creates export/M3/ and export/M3.zip
    python tools/export_member.py --all              # M2, M3 and M4 at once

The package contains: the member's OWN files, the SHARED contract files (read-only context), and README_MEMBER.md
(setup + how to run their tests with the sample data). Standard library only.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ownership import REPO, all_files, files_for, load_manifest, owner_of  # noqa: E402

README = """# {member} ({name}): {role}

You own the files listed in FILES.txt under "OWNED". Files under "SHARED" are the team's contract: read them, do not change them
without telling the Leader (M1).

## 1. Set up (once, about 3 minutes; Python 3.11 or newer)
Windows PowerShell:
    cd backend
    python -m venv .venv
    .venv\\Scripts\\activate
    pip install -r requirements.txt
macOS / Linux:
    cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt

No database, internet or ML download is needed to run your tests.

## 2. Run YOUR tests (from the backend folder)
    python -m pytest {tests} -v

Right now many tests show SKIPPED "not implemented yet": that is expected. Each skip is a function you must write. Open the
stub file named in the skip message, read its docstring (it is the specification), implement it, rerun the tests until they pass.
The sample inputs your tests use are in tests/sample_data/*.json: open them, they show realistic complaints.

## 3. Try your code by hand with sample data
Start `python` in the backend folder and, for example:
    from tests.fakes import make_complaint, FakeEmbedder
    # then import your module from app/... and call it with the sample values

## 4. Rules
- Keep the first line of every file you create:  # Owner: {member} ({short})
- Do not edit files you do not own. Need a change in a shared contract? Ask the Leader.
- Before sending your work back: `python -m pytest {tests}` must have no failures (skips are fine only for things you do not own).
- Config values (thresholds, limits) must come from app/core/config.py, never be hardcoded.

## 5. Your presentation topic
{role}. Be ready to explain every file you own, why the design choice was made (docs/01-design/*.md and the ADRs the Leader shares),
two alternatives, and how you would change it if the panel asks.
"""


def export(member: str) -> Path:
    manifest = load_manifest()
    spec = manifest["members"][member]
    owned, shared = files_for(member, manifest)
    out = REPO / "export" / member
    if out.exists():
        shutil.rmtree(out)
    for rel in owned + shared:
        dest = out / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / rel, dest)
    short = spec["role"].split(",")[0]
    (out / "README_MEMBER.md").write_text(
        README.format(member=member, name=spec["name"], role=spec["role"], tests=spec["tests"], short=short), encoding="utf-8")
    lines = ["OWNED (you write and defend these)"] + [f"  {f}" for f in owned] + ["", "SHARED (read-only contract)"] + [f"  {f}" for f in shared]
    (out / "FILES.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    zip_path = REPO / "export" / f"{member}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in out.rglob("*"):
            if f.is_file():
                z.write(f, f.relative_to(out))
    print(f"{member}: {len(owned)} owned + {len(shared)} shared files -> {zip_path}")
    return zip_path


def table() -> None:
    manifest = load_manifest()
    print(f"{'FILE':<70} OWNER")
    for f in all_files():
        if f.startswith(("docs/", "export/")):
            continue
        print(f"{f:<70} {owner_of(f, manifest) or '(unowned)'}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("member", nargs="?", help="M2, M3 or M4 (M1 = the whole repo, no export needed)")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args()
    if args.table:
        table()
    elif args.all:
        for m in ("M2", "M3", "M4"):
            export(m)
    elif args.member:
        export(args.member.upper())
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
