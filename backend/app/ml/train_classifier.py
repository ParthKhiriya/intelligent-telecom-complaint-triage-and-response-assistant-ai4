# Owner: M3 (ML)
"""Entry point (from backend/):  python -m app.ml.train_classifier
Reads data/complaints_labelled.jsonl, trains on a stratified 80% split (seed 42), saves models/classifier.joblib and
models/split_ids.json (which ids were used for training, so evaluation never tests on training data).
Prints a one-line summary."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from sklearn.model_selection import train_test_split

from app.core.config import get_settings
from app.triage.classifier import CategoryClassifier

SEED = 42
TEST_FRACTION = 0.2


def load_rows(path: Path) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run  python -m scripts.generate_dataset  first")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def train_and_save(data_path: Path, models_dir: Path) -> tuple[CategoryClassifier, dict]:
    rows = load_rows(data_path)
    train_rows, test_rows = train_test_split(rows, test_size=TEST_FRACTION, random_state=SEED,
                                             stratify=[r["label_category"] for r in rows])
    clf = CategoryClassifier.train([r["text"] for r in train_rows], [r["label_category"] for r in train_rows], seed=SEED)
    correct = sum(clf.predict(r["text"]).category.value == r["label_category"] for r in test_rows)
    models_dir.mkdir(parents=True, exist_ok=True)
    clf.save(str(models_dir / "classifier.joblib"))
    split = {"train": [r["id"] for r in train_rows], "test": [r["id"] for r in test_rows]}
    (models_dir / "split_ids.json").write_text(json.dumps(split), encoding="utf-8")
    return clf, {"train": len(train_rows), "test": len(test_rows), "accuracy": correct / len(test_rows)}


def main() -> None:
    settings = get_settings()
    try:
        _, summary = train_and_save(Path(settings.data_dir) / "complaints_labelled.jsonl", Path(settings.models_dir))
    except FileNotFoundError as exc:
        print(exc, file=sys.stderr)
        sys.exit(1)
    print(f"trained on {summary['train']}, held-out accuracy {summary['accuracy']:.3f} on {summary['test']} "
          f"(optimistic: template data; see hard test set in Step 5)")


if __name__ == "__main__":
    main()
