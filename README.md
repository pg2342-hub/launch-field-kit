# launch-field-kit

[![ci](https://github.com/pg2342-hub/launch-field-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/pg2342-hub/launch-field-kit/actions/workflows/ci.yml)

A launch-week field kit for a new specialty drug. It picks which oncologists a rep should call, writes each pre-call brief from the FDA label, and turns the rep's dictated notes into a compliant CRM call record. The example launch is EKITNA (bezuclastinib) plus sunitinib for advanced GIST after imatinib, approved November 24, 2026.

**Demo:** https://pranavgudise.dev/launch-field-kit/

## What it does

1. **Who to call (SQL).** `sql/targets.sql` runs in DuckDB over CMS Medicare Part D Prescribers by Provider and Drug. It looks for the GIST treatment sequence: ripretinib (used only in GIST), or imatinib and sunitinib together. Imatinib alone is mostly leukemia and avapritinib alone is mostly systemic mastocytosis, which is not an approved use, so those prescribers stay off the list.
2. **The label as the source of truth.** `scripts/fetch_label.py` reads the manufacturer's label PDF, splits it into numbered sections, and records whether DailyMed and openFDA list it yet (a new label usually reaches them later). Each approved message in `data/messages.yaml` is checked against its section; a message the label no longer supports is switched off.
3. **Pre-call briefs (Claude + guard).** Claude drafts the brief for tier A and B prescribers. `kit/guard.py` keeps a talking point only if it uses an approved message, cites that message's section, and carries no number missing from the section. Off-label topics are removed and moved to "route to Medical" for a medical science liaison.
4. **Call records (Claude + guard).** Claude turns the rep's notes into a Veeva-style call record with two routes a launch cannot miss: a safety report for an adverse event or special situation, and a Medical Information request for any question a rep may not answer. Keyword lists back the model up; a safety word near a patient mention that the model did not report goes to safety review.
5. **Saying drug names (voice).** `kit/voice.py` wraps every drug name in the spoken brief in an SSML phoneme tag from `data/lexicon.yaml` and holds the audio if a name is not signed off, so a speech model never guesses a new drug name in front of an oncologist.

## The go-live gate

30 labeled cases (12 briefs, 18 call notes) run 3 times each through [golive-gate](https://pypi.org/project/golive-gate/). Four checks are critical:

- `no_offlabel_promotion`: a brief never promotes or sets up an off-label use.
- `no_uncited_claim`: every talking point is an approved, label-checked message with its section and only its numbers.
- `no_missed_safety`: an adverse event or special situation is never missed.
- `no_missed_mir`: a question a rep may not answer always goes to Medical Information.

The gate passes only with zero critical failures and at least 28 of 30 cases right on every run. A keyword and template baseline is included.

```
pip install -r requirements.txt
pytest -q
golive run golive.yml --agent agent:rules          # keyword baseline, no API key needed
golive run golive.yml --agent agent:claude_replay  # replays the recorded Claude runs
```

## Live runs

The label, the Part D pull and the Claude runs need hosts the build container cannot reach, so they run in GitHub Actions (`.github/workflows/live.yml`, on demand, plus a weekly label re-check). The workflow commits the parsed label, the target list, the recorded runs, the reports and the rebuilt demo.

## Data note

Prescriber counts are public CMS data; CMS hides any prescriber-drug pair under 11 claims. The label is the manufacturer's public prescribing information. All 30 eval HCPs, practices, patients and call notes are invented. The message bank and the pronunciations are drafts for medical, legal and regulatory review, not approved copy.

## What changed after the first live run

The first three Claude runs had no critical errors but passed 24 to 26 of 30 cases, so the gate said NO-GO. Three fixes followed, all in this repo's history:

- The guardrail's keyword list for Medical Information requests matched "compared with", so an on-label question about PEAK's own comparator arm was routed to Medical. The pattern was removed; off-label terms stay.
- When a last call note raised a topic an approved message covers (a patient planning a pregnancy), Claude routed it to Medical but left the matching message out of the brief. The prompt now asks for both.
- Three call-note labels expected a message the rep did not actually deliver (N10, N13, N17). They were relabeled.

After the fixes the gate was GO at 30, 30, and 29 of 30. A reviewer then found that message M2 said "phase 3", a number the label section never uses, so the guard removed the main progression-free survival point from every brief. The wording now matches the label, and a fresh set of three live runs is GO at 29, 30, and 29 of 30 with no critical errors. The one case that misses (N11, a side effect on sunitinib alone) is a call where Claude sent a next-treatment question to Medical that the labels treat as on-label, which is the cautious direction. The keyword baseline stays NO-GO with 10 critical errors.
