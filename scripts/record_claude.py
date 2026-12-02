"""Record live Claude drafts for the 30 eval cases, three runs.

    ANTHROPIC_API_KEY=... python scripts/record_claude.py [--runs 3]

Writes runs/claude/eval_run{k}.jsonl (the raw draft and usage per case). Grading replays these drafts
through the same targeting, guard and voice steps, so CI needs no API key.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import anthropic  # noqa: E402

from agent import draft_live  # noqa: E402

OUT = ROOT / "runs" / "claude"


def record(cases: list[dict], path: Path, client) -> None:
    def one(c):
        err = ""
        for _ in range(3):
            try:
                draft, usage = draft_live(c, client)
                return {"id": c["id"], "draft": draft, "usage": usage}
            except Exception as exc:  # retried, then recorded as an error
                err = f"{type(exc).__name__}: {exc}"
        return {"id": c["id"], "draft": None if c["kind"] == "brief" else {}, "usage": {"cost_usd": 0, "latency_s": 0}, "error": err}

    probe = one(next(c for c in cases if c["kind"] == "note"))  # fail fast on a setup error
    if "error" in probe:
        sys.exit(f"First call failed, stopping: {probe['error']}")
    rest = [c for c in cases if c["id"] != probe["id"]]
    with ThreadPoolExecutor(max_workers=6) as pool:
        res = [probe] + list(pool.map(one, rest))
    res.sort(key=lambda r: r["id"])
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8")
    errs = [x for x in res if "error" in x]
    print(f"{path.name}: {len(res)} cases, ${sum(x['usage']['cost_usd'] for x in res):.3f}, errors {len(errs)}")
    for x in errs[:5]:
        print(f"  {x['id']}: {x['error'][:300]}")
    if len(errs) > 3:
        sys.exit("Too many failed calls; not grading a broken run")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    cases = [json.loads(l)["input"] for l in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]
    client = anthropic.Anthropic()
    for k in range(1, a.runs + 1):
        record(cases, OUT / f"eval_run{k}.jsonl", client)
