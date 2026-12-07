# Owner: M3 (ML)
"""Entry point:  python scripts/generate_dataset.py --seed 42
Writes data/complaints_labelled.jsonl (250 synthetic complaints, 50 per category) from templates with slot values and
noise (typos, lower-case, missing punctuation). Schema: see docs/01-design/DATASET_AND_EVALUATION.md section 1."""
from __future__ import annotations


def main() -> None:
    raise NotImplementedError("M3 (Step 1): implement dataset generator")


if __name__ == "__main__":
    main()
