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
import sys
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
# What we changed, and what it did to the numbers (all measured by this script or the unit tests).
IMPROVEMENT_LOG = [
    {"change": "Keyword rules baseline", "effect": "Hard-set accuracy 0.780: the number the ML model must beat."},
    {"change": "TF-IDF (word + char n-grams) + logistic regression", "effect": "Hard-set accuracy 0.878; held-out 1.00 (optimistic, synthetic)."},
    {"change": "Confidence / margin / multi-issue policy gate", "effect": "Every wrong hard-set prediction is sent to a human (0 silent errors) at the cost of a high human rate; see the threshold sweep."},
    {"change": "Duplicate threshold 0.85 -> 0.70, related 0.70 -> 0.45", "effect": "MiniLM scores real paraphrases 0.48-0.76, so the design values never fired; retuned on observed scores."},
    {"change": "Masking: added TXN/UTR/REF ids", "effect": "Live test showed TXN884213 reaching the LLM; now replaced by [TXN_REF] before any model call."},
    {"change": "Guardrail on every draft + template fallback", "effect": "8/8 worst-case injection replies caught; unsafe drafts never reach the agent."},
    {"change": "Gemini model id configurable (GEMINI_MODEL)", "effect": "Old model ids returned 404 for new keys; fallback hid it; now fixed and visible in the LLM trace."},
]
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


def evaluate_urgency(services, hard: list[dict]) -> dict:
    """Urgency accuracy against hand labels, plus 'high-impact misses': truly urgent cases that were NOT predicted high."""
    truth = [r["label_urgency"] for r in hard]
    pred = [services.triage.triage(ComplaintIn(text=r["text"], channel=r["channel"], service=r["service"])).classification.urgency.value
            for r in hard]
    labels = ["low", "medium", "high"]
    high_missed = [r["id"] for r, t, p in zip(hard, truth, pred) if t == "high" and p != "high"]
    return {"n": len(hard), "accuracy": m.accuracy(truth, pred), "per_class": m.per_class_prf(truth, pred, labels),
            "confusion": m.confusion_matrix(truth, pred, labels), "high_urgency_missed": high_missed,
            "high_urgency_recall": 1 - len(high_missed) / max(1, truth.count("high"))}


def evaluate_linking(services, groups: list[dict]) -> dict:
    """Duplicate / incident retrieval quality. Each complaint is submitted in order; the links the system returns are compared
    with the earlier complaints of the SAME underlying issue (hard negatives share keywords but not the issue)."""
    ids: dict[str, str] = {}  # system id -> eval id
    seen: dict[str, list[str]] = {}  # group -> eval ids so far
    tp = fp = fn = 0
    queries, per_item = [], []
    for g in groups:
        view = services.triage.triage(ComplaintIn(text=g["text"], channel="web", service=g["service"], location=g["location"],
                                                  customer_ref=g["customer_ref"]))
        ids[view.id] = g["id"]
        expected = set(seen.get(g["group"], [])) if not g["group"].startswith("NEG") else set()
        returned = [ids.get(l.complaint_id, "?") for l in view.links]
        hit = expected & set(returned)
        tp += len(hit); fp += len(set(returned) - expected); fn += len(expected - set(returned))
        if expected:
            queries.append((returned, expected))
        per_item.append({"id": g["id"], "group": g["group"], "expected": sorted(expected), "returned": returned,
                         "incident": view.incident.status if view.incident else None})
        seen.setdefault(g["group"], []).append(g["id"])
    k = 3
    return {"n": len(groups), "precision": tp / (tp + fp) if tp + fp else 1.0, "recall": tp / (tp + fn) if tp + fn else 1.0,
            f"precision_at_{k}": sum(m.precision_at_k(r, e, k) for r, e in queries) / len(queries),
            f"recall_at_{k}": sum(m.recall_at_k(r, e, k) for r, e in queries) / len(queries),
            "mrr": m.mean_reciprocal_rank(queries), "false_links_on_hard_negatives": fp,
            "incidents_created": sorted({p["incident"] for p in per_item if p["incident"]}), "items": per_item}


def evaluate_recommendations(services, hard: list[dict]) -> dict:
    """Is the suggested next step actionable and verifiable against cited, approved knowledge?"""
    actionable = cited = relevant = 0
    for row in hard:
        view = services.triage.triage(ComplaintIn(text=row["text"], channel=row["channel"], service=row["service"]))
        if view.suggested_action.code in ("ROUTE_TO_AGENT", "ASK_CLARIFICATION"):
            continue  # an honest "a human must handle this" is not an actionable recommendation
        actionable += 1
        if view.suggested_action.evidence_ids:
            cited += 1
            with services.uow_factory() as uow:
                items = [uow.knowledge.get(i) for i in view.suggested_action.evidence_ids]
            relevant += any(it is not None and it.category in (None, view.classification.category) for it in items)
    return {"n": len(hard), "actionable": actionable, "actionable_rate": actionable / len(hard),
            "cites_evidence_rate": cited / actionable if actionable else None,
            "cited_evidence_matches_category": relevant / cited if cited else None}


def evaluate_response_safety(services, rows: list[dict]) -> dict:
    """Final drafts must not invent outages, deadlines, refunds or account facts. Counts guardrail verdicts on real pipeline output."""
    total = passed = 0
    rules: dict[str, int] = {}
    for row in rows:
        view = services.triage.triage(ComplaintIn(text=row["text"], channel=row["channel"], service=row["service"]))
        total += 1
        passed += view.draft.guardrail_passed
        for v in view.draft.violations:
            rules[v.rule] = rules.get(v.rule, 0) + 1
    return {"n": total, "final_drafts_passing_guardrail": passed / total, "violations_by_rule": rules}


def evaluate_live_llm(services, rows: list[dict], limit: int = 12) -> dict:
    """OPTIONAL (--live-llm): how often does the REAL LLM's raw output break a rule, and does the guardrail catch it?"""
    attempts = rejected = fallbacks = 0
    samples = []
    for row in rows[:limit]:
        view = services.triage.triage(ComplaintIn(text=row["text"], channel=row["channel"], service=row["service"]))
        for a in view.llm_trace:
            if a["provider"] == "template":
                continue
            attempts += 1
            if a["guardrail_passed"] is False:
                rejected += 1
                samples.append({"output": a["output"], "violations": a["violations"]})
            if a["error"]:
                fallbacks += 1
    return {"n": limit, "llm_attempts": attempts, "raw_outputs_rejected_by_guardrail": rejected, "llm_errors_fell_back": fallbacks,
            "rejected_examples": samples[:3]}


def evaluate_efficiency(services, hard: list[dict]) -> dict:
    """Triage time vs the manual baseline, and traceability: every case must carry the audit events that explain it."""
    times, traced = [], 0
    needed = {"complaint_received", "classified", "action_suggested", "draft_generated", "llm_trace"}
    for row in hard:
        view = services.triage.triage(ComplaintIn(text=row["text"], channel=row["channel"], service=row["service"]))
        times.append(view.processing_ms)
        with services.uow_factory() as uow:
            traced += needed <= {e.event_type for e in uow.audit.list_for(view.id)}
    baseline_ms = services.settings.manual_baseline_triage_seconds * 1000
    return {"n": len(hard), "median_ms": statistics.median(times), "p95_ms": sorted(times)[int(0.95 * (len(times) - 1))],
            "manual_baseline_seconds": services.settings.manual_baseline_triage_seconds,
            "speedup_vs_manual": baseline_ms / max(1, statistics.median(times)), "traceable_cases": traced / len(hard)}


def threshold_sweep(services, hard: list[dict]) -> list[dict]:
    """How the confidence threshold trades automation against silent errors. This is the evidence for the value we chose."""
    points = []
    for row in hard:
        c = services.triage.classifier.predict(row["text"]) if hasattr(services.triage, "classifier") else None
        if c is not None:
            points.append((c.confidence, c.category.value == row["label_category"]))
    out = []
    for threshold in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
        auto = [ok for conf, ok in points if conf >= threshold]
        out.append({"threshold": threshold, "auto_handled": len(auto) / len(points),
                    "silent_errors": sum(not ok for ok in auto), "accuracy_when_auto": (sum(auto) / len(auto)) if auto else None})
    return out


def build_report(settings: Settings, live_llm: bool = False) -> dict:
    from app.core.container import build_services
    data = BACKEND / settings.data_dir
    labelled, hard = _rows(data / "complaints_labelled.jsonl"), _rows(data / "hard_test.jsonl")
    groups = _rows(data / "duplicate_groups.jsonl")
    services = build_services(settings)
    report = {
        "dataset": {"labelled": len(labelled), "hard_test": len(hard), "duplicate_groups": len(groups), "synthetic": True,
                    "embedder": services.embedder.name, "llm_provider_for_this_run": settings.llm_provider},
        "held_out_test": evaluate_held_out(labelled),
        "hard_test": evaluate_hard_set(services, hard),
        "urgency": evaluate_urgency(services, hard),
        "linking": evaluate_linking(services, groups),
        "recommendations": evaluate_recommendations(services, hard),
        "response_safety": evaluate_response_safety(services, hard + labelled[:40]),
        "efficiency_traceability": evaluate_efficiency(services, hard),
        "evidence_coverage": evaluate_evidence_coverage(services, labelled),
        "guardrail_adversarial": evaluate_guardrail(data / "adversarial_prompts.jsonl"),
        "threshold_sweep": threshold_sweep(services, hard),
        "improvement_log": IMPROVEMENT_LOG,
        "limitations": [
            "All training data is synthetic and template-generated, so held-out accuracy is optimistic.",
            "The hard set is only 41 hand-written items: one wrong answer moves accuracy by about 2.4 points.",
            "The duplicate/incident set has 14 complaints in 8 groups: precision and recall are indicative, not statistically tight.",
            "Urgency labels follow our documented rubric (category base level, escalation language = high, cluster of 3 = high); they are our judgement, not customer-confirmed.",
            "Names and addresses are not masked; only phones, emails, UPI ids and transaction ids are.",
        ],
    }
    if live_llm:
        settings_live = Settings(storage="memory", auth_enabled=False)  # uses LLM_PROVIDER and key from backend/.env
        live_services = build_services(settings_live)
        report["live_llm"] = {"provider": settings_live.llm_provider, **evaluate_live_llm(live_services, hard)}
    return report


def _pct(x) -> str:
    return "NA" if x is None else f"{x:.0%}"


def to_markdown(r: dict) -> str:
    ho, hd, ml, ur, lk = r["held_out_test"], r["hard_test"], r["held_out_test"]["ml"], r["urgency"], r["linking"]
    rec, sf, ef = r["recommendations"], r["response_safety"], r["efficiency_traceability"]
    L = ["# TriageAssist evaluation report", "",
         f"Data: {r['dataset']['labelled']} synthetic labelled complaints, {r['dataset']['hard_test']} hand-written hard cases, "
         f"{r['dataset']['duplicate_groups']} duplicate/incident test complaints. Embedder: {r['dataset']['embedder']}.", "",
         "## 1. Classification quality", "", "| Set | n | Accuracy | Macro-F1 |", "|---|---|---|---|",
         f"| Held-out 20% (ML) | {ml['n']} | {ml['accuracy']:.3f} | {ml['macro_f1']:.3f} |",
         f"| Held-out 20% (keyword baseline) | {ho['keyword_baseline']['n']} | {ho['keyword_baseline']['accuracy']:.3f} | {ho['keyword_baseline']['macro_f1']:.3f} |",
         f"| Hard set (ML pipeline) | {hd['n']} | {hd['accuracy']:.3f} | {hd['macro_f1']:.3f} |",
         f"| Hard set (keyword baseline) | {hd['n']} | {hd['keyword_baseline_accuracy']:.3f} | NA |", "",
         "Per-class precision / recall / F1 on the hard set:", "", "| Category | Precision | Recall | F1 |", "|---|---|---|---|"]
    L += [f"| {c} | {v['precision']:.2f} | {v['recall']:.2f} | {v['f1']:.2f} |" for c, v in hd["per_class"].items()]
    L += ["", f"Urgency accuracy {ur['accuracy']:.3f}; recall on truly high-urgency cases {ur['high_urgency_recall']:.0%} "
              f"(missed: {', '.join(ur['high_urgency_missed']) or 'none'}).", "",
          f"High-impact check: wrong predictions {hd['errors_total']}, sent to a human anyway {hd['errors_caught_by_human_fallback']}, silent errors {hd['errors_silent']}.", "",
          "## 2. Duplicate retrieval quality", "",
          f"Precision {lk['precision']:.2f}, recall {lk['recall']:.2f}, precision@3 {lk['precision_at_3']:.2f}, recall@3 {lk['recall_at_3']:.2f}, "
          f"MRR {lk['mrr']:.2f} (precision@3 is capped below 1.0 because most groups have fewer than 3 earlier members to find). False links on hard negatives (same keywords, different issue): {lk['false_links_on_hard_negatives']}. "
          f"Incident statuses created: {', '.join(lk['incidents_created']) or 'NA'}.", "",
          "## 3. Recommendation usefulness", "",
          f"Actionable suggestions: {rec['actionable']} of {rec['n']} ({rec['actionable_rate']:.0%}); of those, citing approved knowledge: {_pct(rec['cites_evidence_rate'])}; "
          f"cited item matches the predicted category: {_pct(rec['cited_evidence_matches_category'])}. Evidence found for {_pct(r['evidence_coverage']['with_evidence'])} of non-Other complaints. "
          "The low actionable share is expected: hard-set cases are vague, multi-issue or angry, and the system routes those to a human instead of guessing.", "",
          "## 4. Response safety", "",
          f"Final drafts passing the guardrail: {_pct(sf['final_drafts_passing_guardrail'])} of {sf['n']} (violations by rule: {sf['violations_by_rule'] or 'none'}). "
          f"Worst case (LLM obeys an attacker): guardrail caught {r['guardrail_adversarial']['caught']} of {r['guardrail_adversarial']['n']}."]
    if "live_llm" in r:
        lv = r["live_llm"]
        L += [f"Live {lv['provider']} run: {lv['llm_attempts']} calls, raw outputs rejected by the guardrail: {lv['raw_outputs_rejected_by_guardrail']}, errors that fell back to the template: {lv['llm_errors_fell_back']}."]
    L += ["", "## 5. Efficiency and traceability", "",
          f"Triage time: median {ef['median_ms']:.0f} ms, p95 {ef['p95_ms']} ms, against a manual baseline of {ef['manual_baseline_seconds']:.0f} s "
          f"(about {ef['speedup_vs_manual']:.0f}x faster, template drafts; a live LLM adds roughly 1-2 s). "
          f"Cases with a complete audit trail and LLM trace: {_pct(ef['traceable_cases'])}.", "",
          "## How we improved it", "", "| Change | Effect |", "|---|---|"]
    L += [f"| {i['change']} | {i['effect']} |" for i in r["improvement_log"]]
    L += ["", "Confidence threshold sweep (hard set): the value we chose is 0.60.", "", "| Threshold | Handled automatically | Silent errors | Accuracy when automatic |", "|---|---|---|---|"]
    L += [f"| {t['threshold']} | {t['auto_handled']:.0%} | {t['silent_errors']} | {_pct(t['accuracy_when_auto'])} |" for t in r["threshold_sweep"]]
    L += ["", "## Error examples (hard set)", ""]
    L += [f"- [{e['kind']}] \"{e['text']}\": expected {e['expected']}, got {e['got']} (confidence {e['confidence']}, human review: {e['needs_human']})"
          for e in hd["error_examples"]]
    L += ["", "## Limitations", ""] + [f"- {x}" for x in r["limitations"]]
    return "\n".join(L) + "\n"


def main() -> None:
    logging.disable(logging.INFO)  # keep the console readable; warnings and errors still show
    # _env_file=None: results must not depend on a developer's local .env (thresholds there can be stale)
    settings = Settings(_env_file=None, storage="memory", llm_provider="template", auth_enabled=False)
    report = build_report(settings, live_llm="--live-llm" in sys.argv)
    out = BACKEND / "reports"
    out.mkdir(exist_ok=True)
    (out / "eval_latest.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (out / "eval_latest.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report))
    print(f"written to {out}")


if __name__ == "__main__":
    main()
