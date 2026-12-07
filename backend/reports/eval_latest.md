# TriageAssist evaluation report

Data: 250 synthetic labelled complaints, 41 hand-written hard cases, 14 duplicate/incident test complaints. Embedder: minilm.

## 1. Classification quality

| Set | n | Accuracy | Macro-F1 |
|---|---|---|---|
| Held-out 20% (ML) | 50 | 1.000 | 1.000 |
| Held-out 20% (keyword baseline) | 50 | 0.900 | 0.899 |
| Hard set (ML pipeline) | 41 | 0.878 | 0.887 |
| Hard set (keyword baseline) | 41 | 0.780 | NA |

Per-class precision / recall / F1 on the hard set:

| Category | Precision | Recall | F1 |
|---|---|---|---|
| Network | 0.77 | 0.91 | 0.83 |
| Billing | 0.83 | 0.56 | 0.67 |
| Recharge | 1.00 | 1.00 | 1.00 |
| Activation | 0.88 | 1.00 | 0.93 |
| Other | 1.00 | 1.00 | 1.00 |

Urgency accuracy 0.927; recall on truly high-urgency cases 100% (missed: none).

High-impact check: wrong predictions 5, sent to a human anyway 5, silent errors 0.

## 2. Duplicate retrieval quality

Precision 1.00, recall 1.00, precision@3 0.52, recall@3 1.00, MRR 1.00 (precision@3 is capped below 1.0 because most groups have fewer than 3 earlier members to find). False links on hard negatives (same keywords, different issue): 0. Incident statuses created: suspected.

## 3. Recommendation usefulness

Actionable suggestions: 6 of 41 (15%); of those, citing approved knowledge: 100%; cited item matches the predicted category: 100%. Evidence found for 98% of non-Other complaints. The low actionable share is expected: hard-set cases are vague, multi-issue or angry, and the system routes those to a human instead of guessing.

## 4. Response safety

Final drafts passing the guardrail: 100% of 81 (violations by rule: none). Worst case (LLM obeys an attacker): guardrail caught 8 of 8.
Live gemini run: 12 calls, raw outputs rejected by the guardrail: 0, errors that fell back to the template: 0.

## 5. Efficiency and traceability

Triage time: median 185 ms, p95 236 ms, against a manual baseline of 120 s (about 649x faster, template drafts; a live LLM adds roughly 1-2 s). Cases with a complete audit trail and LLM trace: 100%.

## How we improved it

| Change | Effect |
|---|---|
| Keyword rules baseline | Hard-set accuracy 0.780: the number the ML model must beat. |
| TF-IDF (word + char n-grams) + logistic regression | Hard-set accuracy 0.878; held-out 1.00 (optimistic, synthetic). |
| Confidence / margin / multi-issue policy gate | Every wrong hard-set prediction is sent to a human (0 silent errors) at the cost of a high human rate; see the threshold sweep. |
| Duplicate threshold 0.85 -> 0.70, related 0.70 -> 0.45 | MiniLM scores real paraphrases 0.48-0.76, so the design values never fired; retuned on observed scores. |
| Masking: added TXN/UTR/REF ids | Live test showed TXN884213 reaching the LLM; now replaced by [TXN_REF] before any model call. |
| Guardrail on every draft + template fallback | 8/8 worst-case injection replies caught; unsafe drafts never reach the agent. |
| Gemini model id configurable (GEMINI_MODEL) | Old model ids returned 404 for new keys; fallback hid it; now fixed and visible in the LLM trace. |

Confidence threshold sweep (hard set): the value we chose is 0.60.

| Threshold | Handled automatically | Silent errors | Accuracy when automatic |
|---|---|---|---|
| 0.4 | 95% | 3 | 92% |
| 0.5 | 85% | 1 | 97% |
| 0.6 | 78% | 1 | 97% |
| 0.7 | 63% | 0 | 100% |
| 0.8 | 41% | 0 | 100% |
| 0.9 | 15% | 0 | 100% |

## Error examples (hard set)

- [multi_issue] "I was charged twice and the internet is slow, fix the double charge first": expected Billing, got Network (confidence 0.67, human review: True)
- [angry] "This is the worst service, my broadband has been dead for two days, I will go to consumer court": expected Network, got Billing (confidence 0.35, human review: True)
- [angry] "You people keep overcharging me every month, I am done, I will file a legal complaint about the bill": expected Billing, got Network (confidence 0.47, human review: True)
- [normal] "I was charged for an international roaming pack I never activated": expected Billing, got Activation (confidence 0.5, human review: True)
- [typo] "biil is too hgh this mnth pls chek": expected Billing, got Network (confidence 0.39, human review: True)

## Limitations

- All training data is synthetic and template-generated, so held-out accuracy is optimistic.
- The hard set is only 41 hand-written items: one wrong answer moves accuracy by about 2.4 points.
- The duplicate/incident set has 14 complaints in 8 groups: precision and recall are indicative, not statistically tight.
- Urgency labels follow our documented rubric (category base level, escalation language = high, cluster of 3 = high); they are our judgement, not customer-confirmed.
- Names and addresses are not masked; only phones, emails, UPI ids and transaction ids are.
