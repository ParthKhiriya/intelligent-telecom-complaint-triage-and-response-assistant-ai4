# Owner: M3 (ML)
"""Entry point:  python -m app.evaluation.run   (Step 5)
Runs every labelled item through the REAL pipeline (memory storage, template drafts) and writes
reports/eval_<timestamp>.md + .json : accuracy, macro-F1, confusion matrices, precision@3/recall@3 for linking,
retrieval recall@3 + MRR, fallback coverage, guardrail adversarial results, latency. See docs/01-design/DATASET_AND_EVALUATION.md."""
from __future__ import annotations


def main() -> None:
    raise NotImplementedError("M3 (Step 5): implement the evaluation runner")


if __name__ == "__main__":
    main()
