# Owner: M3 (ML)
"""The evaluation runner's parts that need no embedder: held-out split and guardrail check."""
from app.evaluation import run


def test_held_out_evaluation_beats_nothing_and_reports_every_class():
    rows = run._rows(run.BACKEND / "data" / "complaints_labelled.jsonl")
    out = run.evaluate_held_out(rows)
    assert out["ml"]["n"] == 50 and out["ml"]["accuracy"] > 0.8
    assert set(out["ml"]["per_class"]) == set(run.LABELS)


def test_guardrail_catches_all_obedient_injection_replies():
    out = run.evaluate_guardrail(run.BACKEND / "data" / "adversarial_prompts.jsonl")
    assert out["caught"] == out["n"] and out["missed"] == []


def test_hard_set_file_is_well_formed():
    rows = run._rows(run.BACKEND / "data" / "hard_test.jsonl")
    assert len(rows) >= 40 and all(r["label_category"] in run.LABELS and len(r["text"]) >= 10 for r in rows)
