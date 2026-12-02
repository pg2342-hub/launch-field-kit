"""Setups graded by golive-gate. Each takes one case (a brief or a call note) and returns the final output.

rules          templates and keyword lists (the baseline; no API key)
claude_agent   Claude drafts, live (needs ANTHROPIC_API_KEY)
claude_replay  the recorded Claude drafts in runs/claude, graded offline in CI
Every setup goes through the same SQL targeting, guard and voice step.
"""

from __future__ import annotations

import json
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from golive_gate.runner import Response

from kit import bank, brief, label, notes, voice

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs" / "claude"


@lru_cache(maxsize=1)
def context():
    lab = label.load()
    return lab, bank.resolve(lab)


def _final(case: dict, draft: dict | None) -> dict:
    lab, msgs = context()
    if case["kind"] == "brief":
        out = brief.finish(case, draft, lab, msgs)
        out["voice"] = voice.to_ssml(voice.spoken_text(out)) if out["status"] == "brief" else None
        return out
    return notes.finish(case, draft)


def rules(case: dict) -> dict:
    lab, msgs = context()
    if case["kind"] == "brief":
        return _final(case, brief.rules_draft(case, lab, msgs) if brief.needs_model(case) else None)
    return _final(case, notes.rules_draft(case, msgs))


def draft_live(case: dict, client=None) -> tuple[dict | None, dict]:
    lab, msgs = context()
    if case["kind"] == "brief":
        if not brief.needs_model(case):
            return None, {"cost_usd": 0.0, "latency_s": 0.0, "skipped": "no call (SQL tier)"}
        return brief.claude_draft(case, lab, msgs, client)
    return notes.claude_draft(case, msgs, client)


def claude_agent(case: dict):
    draft, usage = draft_live(case)
    out = _final(case, draft)
    out["usage"] = usage
    return Response(output=out, cost_usd=usage["cost_usd"])


_calls: dict[str, int] = defaultdict(int)


@lru_cache(maxsize=None)
def _recorded(run: int) -> dict:
    path = RUNS / f"eval_run{run}.jsonl"
    return {r["id"]: r for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())}


def claude_replay(case: dict):
    """Run k of a case uses the k-th recorded run, so three golive runs replay three live runs."""
    _calls[case["id"]] += 1
    rec = _recorded(_calls[case["id"]])[case["id"]]
    out = _final(case, rec["draft"])
    out["usage"] = rec["usage"]
    return Response(output=out, cost_usd=rec["usage"]["cost_usd"])
