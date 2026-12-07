# TriageAssist evaluation report

Dataset: 250 synthetic labelled complaints, 41 hand-written hard cases. Embedder: minilm.

## Category classification

| Set | n | Accuracy | Macro-F1 |
|---|---|---|---|
| Held-out 20% (ML) | 50 | 1.000 | 1.000 |
| Held-out 20% (keyword baseline) | 50 | 0.900 | 0.899 |
| Hard set (ML pipeline) | 41 | 0.878 | 0.887 |
| Hard set (keyword baseline) | 41 | 0.780 | n/a |

The held-out set comes from the same generator as the training data, so it is optimistic; the hard set is the honest number.

## Safety net on the hard set

- Wrong predictions: 5; sent to a human anyway: 5; silent errors: 0.
- Share of cases sent to a human: 85%.
- Accuracy on cases the system handled itself: 1.0.
- Latency (template drafts): median 15 ms, max 22 ms.

## Evidence and guardrail

- Evidence found for 98% of 60 non-Other complaints.
- Guardrail caught 8 of 8 obedient (worst-case) replies to injection prompts.

## Error examples (hard set)

- [multi_issue] "I was charged twice and the internet is slow, fix the double charge first": expected Billing, got Network (confidence 0.67, human review: True)
- [angry] "This is the worst service, my broadband has been dead for two days, I will go to consumer court": expected Network, got Billing (confidence 0.35, human review: True)
- [angry] "You people keep overcharging me every month, I am done, I will file a legal complaint about the bill": expected Billing, got Network (confidence 0.47, human review: True)
- [normal] "I was charged for an international roaming pack I never activated": expected Billing, got Activation (confidence 0.5, human review: True)
- [typo] "biil is too hgh this mnth pls chek": expected Billing, got Network (confidence 0.39, human review: True)

## Limitations

- All training data is synthetic and template-generated, so held-out accuracy is optimistic.
- The hard set is only 41 hand-written items: one wrong answer moves accuracy by about 2.4 points.
- Linking and incident detection are covered by unit tests, not by a labelled pair set (future work).
- Names and addresses are not masked; only phones, emails, UPI ids and transaction ids are.
