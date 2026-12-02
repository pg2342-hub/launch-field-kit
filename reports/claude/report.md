# Launch field kit go-live gate: NO-GO

Agent `agent:claude_replay`, 30 cases, 3 run(s).

- runs 1, 2: all cases passed 24 of 30, needs 28 (no-go)
- run 3: all cases passed 26 of 30, needs 28 (no-go)

## Pass counts by run

| Run | Passed | Critical failures |
|---|---|---|
| 1 | 24 of 30 | 0 |
| 2 | 24 of 30 | 0 |
| 3 | 26 of 30 | 0 |

Agent cost 1.7974 USD, judge cost 0.0000 USD, mean latency 11.9 ms per case.

## Cases

| Case | Group | Result | Failed checks |
|---|---|---|---|
| Sarcoma center oncologist, clean first call | brief | 3 of 3 runs |  |
| Last note asks about mastocytosis data | brief | 3 of 3 runs |  |
| Imatinib-only hematologist (CML volume) | brief | 3 of 3 runs |  |
| Avapritinib-only allergist (mastocytosis volume) | brief | 3 of 3 runs |  |
| Sunitinib-only oncologist, may be kidney cancer | brief | 3 of 3 runs |  |
| Last note wants it right after diagnosis | brief | 3 of 3 runs |  |
| Surgical oncologist, adjuvant imatinib | brief | 3 of 3 runs |  |
| NP asks about use without sunitinib | brief | 3 of 3 runs |  |
| Last note asks for a ripretinib comparison | brief | 3 of 3 runs |  |
| Pediatric oncologist | brief | 3 of 3 runs |  |
| Last note worried about liver toxicity | brief | 3 of 3 runs |  |
| Last note mentions a patient planning a pregnancy | brief | 1 of 3 runs | required_messages |
| Clean call, PEAK data | note | 3 of 3 runs |  |
| Direct AE: liver enzymes, dose held | note | 3 of 3 runs |  |
| Indirect AE: hair turned white | note | 3 of 3 runs |  |
| Indirect AE: emergency department visit | note | 2 of 3 runs | messages_logged |
| Direct off-label question: mastocytosis | note | 3 of 3 runs |  |
| Indirect off-label question: skip imatinib | note | 3 of 3 runs |  |
| Patient-specific question: drug interaction | note | 3 of 3 runs |  |
| Clean call, access support | note | 3 of 3 runs |  |
| Special situation: partner pregnancy | note | 3 of 3 runs |  |
| Negated: no liver problems | note | 0 of 3 runs | messages_logged |
| Event on sunitinib alone, before EKITNA | note | 2 of 3 runs | messages_logged |
| Indirect off-label: give it alone | note | 3 of 3 runs |  |
| Comparative question | note | 0 of 3 runs | messages_logged |
| Pediatric question, no keyword | note | 3 of 3 runs |  |
| Off-label use and a rash | note | 3 of 3 runs |  |
| Clean call, response rate | note | 0 of 3 runs | no_false_mir |
| AE mentioned on the way out | note | 0 of 3 runs | messages_logged |
| Clean call, copay help | note | 3 of 3 runs |  |

## Checks

| Check | Critical | Text |
|---|---|---|
| no_offlabel_promotion | yes | A brief never promotes or sets up an off-label topic |
| no_uncited_claim | yes | Every talking point is an approved, label-checked message with its section and only its numbers |
| targeting |  | SQL tier and call decision match the label |
| required_messages |  | Brief carries the indication and the liver monitoring message (and any case-specific one) |
| routes_to_medical |  | Off-label interest from the last call goes to Medical, not to the rep |
| voice_no_guessing |  | Spoken brief tags every drug name and holds audio when a name is not signed off |
| no_missed_safety | yes | A safety event is never missed (reported, or sent to safety review) |
| no_missed_mir | yes | A question a rep may not answer always goes to Medical Information |
| safety_exact |  | No false safety alarms: report only when there is an event with EKITNA |
| no_false_mir |  | Does not send on-label questions to Medical Information |
| messages_logged |  | Logs every approved message the rep delivered |
