"""The FDA label as the only source of truth for what a rep may say.

A launch-week label is a PDF on the company site; DailyMed and openFDA usually list it days or weeks
later. `parse` turns the PDF text into numbered sections ("1", "5.1", "14") so every talking point can
cite one, and `load` reads the parsed copy that scripts/fetch_label.py commits to data/label/.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABEL = ROOT / "data" / "label" / "ekitna.json"
FIXTURE = ROOT / "tests" / "fixtures" / "label_fixture.json"

# Section headings in the Full Prescribing Information: "5.1 Hepatotoxicity", "14 CLINICAL STUDIES".
HEAD = re.compile(r"^\s*(\d{1,2}(?:\.\d{1,2})?)\s+([A-Z][A-Za-z ,/&\-()]{2,80})\s*$")
TOP = {
    "1": "INDICATIONS AND USAGE", "2": "DOSAGE AND ADMINISTRATION", "3": "DOSAGE FORMS AND STRENGTHS",
    "4": "CONTRAINDICATIONS", "5": "WARNINGS AND PRECAUTIONS", "6": "ADVERSE REACTIONS",
    "7": "DRUG INTERACTIONS", "8": "USE IN SPECIFIC POPULATIONS", "10": "OVERDOSAGE", "11": "DESCRIPTION",
    "12": "CLINICAL PHARMACOLOGY", "13": "NONCLINICAL TOXICOLOGY", "14": "CLINICAL STUDIES",
    "16": "HOW SUPPLIED/STORAGE AND HANDLING", "17": "PATIENT COUNSELING INFORMATION",
}


def parse(text: str) -> dict[str, dict]:
    """Split label text into sections. Starts at FULL PRESCRIBING INFORMATION so the highlights box
    and its table of contents (which repeat every heading) are not mistaken for the body."""
    start = text.find("FULL PRESCRIBING INFORMATION")
    body = text[start:] if start >= 0 else text
    # The contents list sits right after the first "FULL PRESCRIBING INFORMATION: CONTENTS";
    # the body begins at the second occurrence of the title.
    second = body.find("FULL PRESCRIBING INFORMATION", 10)
    if "CONTENTS" in body[:120] and second > 0:
        body = body[second:]
    sections: dict[str, dict] = {}
    cur = None
    for line in body.splitlines():
        m = HEAD.match(line)
        if m and _is_heading(m.group(1), m.group(2), sections):
            cur = m.group(1)
            sections[cur] = {"title": m.group(2).strip(), "text": ""}
            continue
        if cur is None and line.strip().startswith("WARNING:"):
            cur = "BW"  # the boxed warning sits between the title and section 1
            sections[cur] = {"title": "Boxed Warning: " + line.strip()[8:].strip().title(), "text": ""}
            continue
        if cur:
            sections[cur]["text"] += line.strip() + " "
    for s in sections.values():
        s["text"] = re.sub(r"\s+", " ", s["text"]).strip()
    return sections


def _is_heading(num: str, title: str, seen: dict) -> bool:
    if num in seen:
        return False
    if "." not in num:
        return TOP.get(num, "").split("/")[0][:8].upper() == title.upper()[:8]
    return num.split(".")[0] in seen  # a subsection only counts once its parent section has started


def load(path: Path | None = None) -> dict:
    """The parsed label. Falls back to the clearly marked test fixture before the first live fetch."""
    p = path or (LABEL if LABEL.exists() else FIXTURE)
    return json.loads(p.read_text(encoding="utf-8"))


def section_text(label: dict, num: str | None) -> str:
    """A section's text, including its subsections (section 7 also returns 7.1 and 7.2)."""
    if not num or num not in label["sections"]:
        return ""
    parts = [label["sections"][num]["text"]]
    if "." not in num:
        parts += [s["text"] for n, s in label["sections"].items() if n.startswith(num + ".")]
    return " ".join(p for p in parts if p)


def find_section(label: dict, title_words: str) -> str | None:
    """Section number whose title contains every word given (case-insensitive), e.g. 'Hepatotoxicity'."""
    words = title_words.lower().split()
    for num, s in label["sections"].items():
        if all(w in s["title"].lower() for w in words):
            return num
    return None
