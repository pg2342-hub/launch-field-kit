"""Pull every Medicare Part D prescriber of the four GIST-related drugs from data.cms.gov.

    python scripts/fetch_partd.py

Finds the newest "Medicare Part D Prescribers - by Provider and Drug" year in the CMS catalog, then pages
through the data API one drug at a time. Writes data/partd/gist_drugs.csv and data/partd/source.json.
CMS hides any prescriber-drug pair with fewer than 11 claims, so only prescribers above that appear.
"""

from __future__ import annotations

import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DRUGS = ["Imatinib Mesylate", "Sunitinib Malate", "Ripretinib", "Avapritinib"]
TITLE = "Medicare Part D Prescribers - by Provider and Drug"
MAP = {"npi": "Prscrbr_NPI", "last_name": "Prscrbr_Last_Org_Name", "first_name": "Prscrbr_First_Name",
       "city": "Prscrbr_City", "state": "Prscrbr_State_Abrvtn", "specialty": "Prscrbr_Type",
       "generic": "Gnrc_Name", "claims": "Tot_Clms", "benes": "Tot_Benes"}


def get_json(url: str, tries: int = 6):
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "launch-field-kit/0.1"}), timeout=120) as r:
                return json.loads(r.read())
        except Exception as exc:  # CMS returns 503s under load; back off and retry
            if k == tries - 1:
                raise
            print(f"  retry {k + 1} after {type(exc).__name__}: {exc}")
            time.sleep(10 * (k + 1))


def latest_api() -> tuple[str, str]:
    cat = get_json("https://data.cms.gov/data.json")
    best = None
    for ds in cat["dataset"]:
        if not ds["title"].startswith(TITLE):
            continue
        for dist in ds.get("distribution", []):
            if dist.get("format") == "API" and dist.get("accessURL"):
                end = (dist.get("temporal") or "") if isinstance(dist.get("temporal"), str) else ""
                key = dist.get("title", "")
                if best is None or key > best[0]:
                    best = (key, dist["accessURL"], end)
    if not best:
        sys.exit("Part D prescriber dataset not found in the CMS catalog")
    return best[0], best[1]


def main() -> None:
    title, api = latest_api()
    print("dataset:", title, api)
    rows = []
    for drug in DRUGS:
        offset, n0 = 0, len(rows)
        while True:
            q = urllib.parse.urlencode({"filter[Gnrc_Name]": drug, "size": 5000, "offset": offset})
            page = get_json(f"{api}?{q}")
            for r in page:
                rows.append({k: r.get(v, "") for k, v in MAP.items()})
            if len(page) < 5000:
                break
            offset += 5000
        print(f"  {drug}: {len(rows) - n0} prescribers")
    if not rows:
        sys.exit("No rows returned")
    out = ROOT / "data" / "partd"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "gist_drugs.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(MAP))
        w.writeheader()
        w.writerows(rows)
    (out / "source.json").write_text(json.dumps({"dataset": title, "api": api, "drugs": DRUGS, "rows": len(rows),
                                                 "fetched": time.strftime("%Y-%m-%d")}, indent=1) + "\n")


if __name__ == "__main__":
    main()
