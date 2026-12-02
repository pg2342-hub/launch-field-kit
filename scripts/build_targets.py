"""Run sql/targets.sql over the Part D pull and write data/targets.csv plus data/targets_summary.json."""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kit.targets import rank_csv  # noqa: E402


def main() -> None:
    rows = rank_csv(ROOT / "data" / "partd" / "gist_drugs.csv")
    with (ROOT / "data" / "targets.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    tiers = Counter(r["tier"] for r in rows)
    by_state = Counter(r["state"] for r in rows if r["tier"] == "A")
    reasons = Counter((r["tier"], r["reason"]) for r in rows)
    summary = {"prescribers": len(rows), "tiers": dict(tiers), "tier_a_states": by_state.most_common(10),
               "reasons": [{"tier": t, "reason": why, "n": n} for (t, why), n in reasons.most_common()],
               "top_a": [{k: r[k] for k in ("state", "specialty", "ripretinib", "sunitinib", "imatinib", "score")}
                         for r in rows if r["tier"] == "A"][:15]}
    (ROOT / "data" / "targets_summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"prescribers": len(rows), "tiers": dict(tiers)}))


if __name__ == "__main__":
    main()
