# Owner: M3 (ML)
"""Entry point:  python -m app.ml.train_classifier
Reads data/complaints_labelled.jsonl, trains on the 80% split (stratified, seed 42), saves models/classifier.joblib
and models/split_ids.json (which ids were used for training). Prints a one-line summary."""
from __future__ import annotations


def main() -> None:
    raise NotImplementedError("M3 (Step 1): implement training CLI")


if __name__ == "__main__":
    main()
