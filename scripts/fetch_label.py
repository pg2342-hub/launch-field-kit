"""Fetch the EKITNA label, parse it into sections, and check the message bank against it.

    python scripts/fetch_label.py

The launch label is a PDF on the manufacturer's site. DailyMed and openFDA usually list a new label
days or weeks after approval, so this also asks both whether they have it yet and records the answer.
Writes data/label/ekitna.json (sections), data/label/ekitna_text.txt (raw text) and
data/label/message_check.json. Runs in GitHub Actions, where these hosts are reachable.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kit import bank, label  # noqa: E402

PDF_URL = "https://www.cogentbio.com/wp-content/uploads/ekitna-label.pdf"
UA = {"User-Agent": "launch-field-kit/0.1 (public label check)"}


def get(url: str) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def registries() -> dict:
    out = {}
    try:
        d = json.loads(get("https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=" + urllib.parse.quote("ekitna")))
        out["dailymed"] = {"listed": d["metadata"]["total_elements"] > 0,
                           "setids": [x["setid"] for x in d.get("data", [])][:3]}
    except Exception as exc:  # recorded, not fatal
        out["dailymed"] = {"error": f"{type(exc).__name__}: {exc}"}
    try:
        get("https://api.fda.gov/drug/label.json?search=openfda.brand_name:EKITNA&limit=1")
        out["openfda"] = {"listed": True}
    except urllib.error.HTTPError as exc:
        out["openfda"] = {"listed": False} if exc.code == 404 else {"error": str(exc)}
    except Exception as exc:
        out["openfda"] = {"error": f"{type(exc).__name__}: {exc}"}
    return out


def main() -> None:
    from pypdf import PdfReader

    pdf = get(PDF_URL)
    text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(pdf)).pages)
    sections = label.parse(text)
    out = {"source": PDF_URL, "fetched": dt.date.today().isoformat(), "sha256": hashlib.sha256(pdf).hexdigest(),
           "pages": len(PdfReader(io.BytesIO(pdf)).pages), "registries": registries(), "sections": sections}
    d = ROOT / "data" / "label"
    d.mkdir(parents=True, exist_ok=True)
    (d / "ekitna_text.txt").write_text(text, encoding="utf-8")
    (d / "ekitna.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    msgs = bank.resolve(out)
    check = {k: {"section": m["section"], "active": m["active"], "missing": m["missing"]} for k, m in msgs.items()}
    (d / "message_check.json").write_text(json.dumps(check, indent=1) + "\n", encoding="utf-8")
    print(f"label: {out['pages']} pages, {len(sections)} sections: {', '.join(sections)}")
    print("registries:", json.dumps(out["registries"]))
    for k, v in check.items():
        print(f"  {k}: section {v['section']} {'ok' if v['active'] else 'OFF ' + ', '.join(v['missing'])}")
    if len(sections) < 8:
        sys.exit("Parsed fewer than 8 sections; check data/label/ekitna_text.txt and kit/label.py")


if __name__ == "__main__":
    main()
