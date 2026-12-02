"""Turn a brief into speech markup for the voice copilot, without letting the TTS model guess drug names.

Every drug name in the spoken text gets an SSML <phoneme> tag from data/lexicon.yaml. A name with no
entry, or an entry not yet approved by medical affairs, puts the audio on hold for review. Drug-like
words are found by name and by common INN stems (-tinib, -mab, -ciclib, ...), so a new name that slips
into a brief is caught even before anyone adds it to the lexicon.
"""

from __future__ import annotations

import html
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
STEMS = re.compile(r"\b[a-z]{3,}(tinib|ciclib|lisib|parib|rafenib|degib|zomib|alkib|mab|cept|tide|stat)\b", re.I)


def lexicon(path: Path | None = None) -> dict[str, dict]:
    raw = yaml.safe_load((path or ROOT / "data" / "lexicon.yaml").read_text(encoding="utf-8"))["names"]
    return {e["name"].lower(): e for e in raw}


def spoken_text(brief: dict) -> str:
    parts = [brief.get("headline", "")] + [tp["text"] for tp in brief.get("talking_points", [])]
    return " ".join(p.strip() for p in parts if p.strip())


def drug_names(text: str, lex: dict) -> list[str]:
    found = {m.group(0) for m in STEMS.finditer(text)}
    for key, e in lex.items():
        for m in re.finditer(rf"\b{re.escape(e['name'])}\b", text, re.I):
            found.add(m.group(0))
    return sorted(found, key=str.lower)


def to_ssml(text: str, lex: dict | None = None) -> dict:
    lex = lex or lexicon()
    names = drug_names(text, lex)
    missing = [n for n in names if n.lower() not in lex]
    unapproved = [n for n in names if n.lower() in lex and lex[n.lower()]["status"] != "approved"]
    out = html.escape(text, quote=False)
    for n in sorted(names, key=len, reverse=True):
        e = lex.get(n.lower())
        if e:
            tag = f'<phoneme alphabet="ipa" ph="{e["ipa"]}">{n}</phoneme>'
            out = re.sub(rf"(?<![\w>\"]){re.escape(n)}(?![\w<])", tag, out)
    status = "hold" if missing or unapproved else "speak"
    return {"ssml": f"<speak>{out}</speak>", "names": names, "missing": missing, "unapproved": unapproved,
            "status": status}


def untagged(ssml: str, names: list[str]) -> list[str]:
    """Drug names that appear in the SSML outside a phoneme tag (should be none)."""
    bare = re.sub(r"<phoneme[^>]*>.*?</phoneme>", "", ssml)
    return [n for n in names if re.search(rf"\b{re.escape(n)}\b", bare, re.I)]
