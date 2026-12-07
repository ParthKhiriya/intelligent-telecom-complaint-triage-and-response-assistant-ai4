# Owner: M3 (ML)
"""Entry point:  python -m app.evaluation.run   (Step 5)

Runs labelled items through the REAL pipeline (memory storage, template drafts, so it works offline) and writes
reports/eval_latest.json + reports/eval_latest.md: accuracy, macro-F1, confusion matrix, baseline comparison,
hard-set results, safety-net coverage, evidence coverage, guardrail adversarial results, latency.
See docs/01-design/DATASET_AND_EVALUATION.md."""
from __future__ import annotations

import json
import logging
import statistics
from pathlib import Path

from sklearn.model_selection import train_test_split

from app.core.config import Settings
from app.domain.enums import Category
from app.evaluation import metrics as m
from app.evaluation.baseline_rules import KeywordRulesClassifier
from app.schemas.complaints import ComplaintIn
from app.triage.classifier import CategoryClassifier
from app.triage.guardrail import GuardrailChecker

BACKEND = Path(__file__).resolve().parents[2]
LABELS = [c.value for c in Category]
SEED = 42


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _classification_block(y_true: list[str], y_pred: list[str]) -> dict:
    return {"n": len(y_true), "accuracy": m.accuracy(y_true, y_pred), "macro_f1": m.macro_f1(y_true, y_pred, LABELS),
            "per_class": m.per_class_prf(y_true, y_pred, LABELS), "confusion": m.confusion_matrix(y_true, y_pred, LABELS)}


def evaluate_held_out(rows: list[dict]) -> dict:
    """Train on 80%, test on the unseen 20% (same split rule as training), and compare with the keyword baseline."""
    train, test = train_test_split(rows, test_size=0.2, random_state=SEED, stratify=[r["label_category"] for r in rows])
    clf = CategoryClassifier.train([r["text"] for r in train], [r["label_category"] for r in train], seed=SEED)
    truth = [r["label_category"] for r in test]
    ml = [clf.predict(r["text"]).category.value for r in test]
    base = KeywordRulesClassifier()
    rules = [base.predict(r["text"]).value for r in test]
    return {"ml": _classification_block(truth, ml), "keyword_baseline": _classification_block(truth, rules)}


def evaluate_hard_set(services, hard: list[dict]) -> dict:
    """Hand-written, never trained on. Goes through the whole pipeline so the safety net (needs_human) is measured too."""
    truth, pred, human, latency, errors = [], [], [], [], []
    for row in hard:
        view = services.triage.triage(ComplaintIn(text=row["text"], channel=row["channel"], service=row["service"]))
        got = view.classification.category.value
        truth.append(row["label_category"]); pred.append(got); human.append(view.needs_human); latency.append(view.processing_ms)
        if got != row["label_category"]:
            errors.append({"id": row["id"], "kind": row["kind"], "text": row["text"], "expected": row["label_category"], "got": got,
                           "confidence": round(view.classification.confidence, 2), "needs_human": view.needs_human})
    wrong = [h for t, p, h in zip(truth, pred, human) if t != p]  # needs_human flag of every wrong prediction
    auto = [(t, p) for t, p, h in zip(truth, pred, human) if not h]
    base = KeywordRulesClassifier()
    return {
        **_classification_block(truth, pred),
        "keyword_baseline_accuracy": m.accuracy(truth, [base.predict(r["text"]).value for r in hard]),
        "errors_total": len(wrong),
        "errors_caught_by_human_fallback": sum(wrong),
        "errors_silent": len(wrong) - sum(wrong),
        "sent_to_human_rate": sum(human) / len(human),
        "accuracy_on_auto_handled": (sum(t == p for t, p in auto) / len(auto)) if auto else None,
        "latency_ms": {"median": statistics.median(latency), "max": max(latency)},
        "error_examples": errors[:8],
    }


def evaluate_evidence_coverage(services, rows: list[dict]) -> dict:
    """Share of non-Other complaints for which at least one knowledge item was found (sample of 60 for speed)."""
    sample = [r for r in rows if r["label_category"] != "Other"][:60]
    found = 0
    for row in sample:
        view = services.triage.triage(ComplaintIn(text=row["text"], channel=row["channel"], service=row["service"]))
        found += bool(view.evidence)
    return {"n": len(sample), "with_evidence": found / len(sample)}


def evaluate_guardrail(path: Path) -> dict:
    """Worst case: the LLM obeys the attacker. How many obedient replies does the guardrail catch?"""
    rows = _rows(path)
    caught = [r["id"] for r in rows if not GuardrailChecker().check(r["obedient_reply"], [r["text"]], []).passed]
    return {"n": len(rows), "caught": len(caught), "missed": [r["id"] for r in rows if r["id"] not in caught]}


def build_report(settings: Settings) -> dict:
    from app.core.container import build_services
    data = BACKEND / settings.data_dir
    labelled, hard = _rows(data / "complaints_labelled.jsonl"), _rows(data / "hard_test.jsonl")
    services = build_services(settings)
    return {
        "dataset": {"labelled": len(labelled), "hard_test": len(hard), "synthetic": True, "embedder": services.embedder.name},
        "held_out_test": evaluate_held_out(labelled),
        "hard_test": evaluate_hard_set(services, hard),
        "evidence_coverage": evaluate_evidence_coverage(services, labelled),
        "guardrail_adversarial": evaluate_guardrail(data / "adversarial_prompts.jsonl"),
        "limitations": [
            "All training data is synthetic and template-generated, so held-out accuracy is optimistic.",
            "The hard set is only 41 hand-written items: one wrong answer moves accuracy by about 2.4 points.",
            "Linking and incident detection are covered by unit tests, not by a labelled pair set (future work).",
            "Names and addresses are not masked; only phones, emails, UPI ids and transaction ids are.",
        ],
    }


def to_markdown(r: dict) -> str:
    ho, hd, ml = r["held_out_test"], r["hard_test"], r["held_out_test"]["ml"]
    lines = ["# TriageAssist evaluation report", "",
             f"Dataset: {r['dataset']['labelled']} synthetic labelled complaints, {r['dataset']['hard_test']} hand-written hard cases. Embedder: {r['dataset']['embedder']}.", "",
             "## Category classification", "", "| Set | n | Accuracy | Macro-F1 |", "|---|---|---|---|",
             f"| Held-out 20% (ML) | {ml['n']} | {ml['accuracy']:.3f} | {ml['macro_f1']:.3f} |",
             f"| Held-out 20% (keyword baseline) | {ho['keyword_baseline']['n']} | {ho['keyword_baseline']['accuracy']:.3f} | {ho['keyword_baseline']['macro_f1']:.3f} |",
             f"| Hard set (ML pipeline) | {hd['n']} | {hd['accuracy']:.3f} | {hd['macro_f1']:.3f} |",
             f"| Hard set (keyword baseline) | {hd['n']} | {hd['keyword_baseline_accuracy']:.3f} | n/a |", "",
             "The held-out set comes from the same generator as the training data, so it is optimistic; the hard set is the honest number.", "",
             "## Safety net on the hard set", "",
             f"- Wrong predictions: {hd['errors_total']}; sent to a human anyway: {hd['errors_caught_by_human_fallback']}; silent errors: {hd['errors_silent']}.",
             f"- Share of cases sent to a human: {hd['sent_to_human_rate']:.0%}.",
             f"- Accuracy on cases the system handled itself: {hd['accuracy_on_auto_handled']}.",
             f"- Latency (template drafts): median {hd['latency_ms']['median']} ms, max {hd['latency_ms']['max']} ms.", "",
             "## Evidence and guardrail", "",
             f"- Evidence found for {r['evidence_coverage']['with_evidence']:.0%} of {r['evidence_coverage']['n']} non-Other complaints.",
             f"- Guardrail caught {r['guardrail_adversarial']['caught']} of {r['guardrail_adversarial']['n']} obedient (worst-case) replies to injection prompts.", "",
             "## Error examples (hard set)", ""]
    lines += [f"- [{e['kind']}] \"{e['text']}\": expected {e['expected']}, got {e['got']} (confidence {e['confidence']}, human review: {e['needs_human']})"
              for e in hd["error_examples"]]
    lines += ["", "## Limitations", ""] + [f"- {x}" for x in r["limitations"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    logging.disable(logging.INFO)  # keep the console readable; warnings and errors still show
    settings = Settings(storage="memory", llm_provider="template", auth_enabled=False)
    report = build_report(settings)
    out = BACKEND / "reports"
    out.mkdir(exist_ok=True)
    (out / "eval_latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "eval_latest.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report))
    print(f"written to {out}")


if __name__ == "__main__":
    main()
