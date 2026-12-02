"""Rules that stand between the model and the rep. The model drafts; these decide what survives.

Briefs: a talking point survives only if it uses an approved message that the live label still
supports, cites that message's section, carries no number missing from that section, and touches no
off-label topic. Anything removed is kept in `dropped` with the reason, and off-label topics move to
`route_to_medical`.

Call notes: keyword lists back up the model on the two things that must never be missed, a safety
event and a question that belongs to Medical Information.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

import yaml

from kit.label import section_text

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
NUM = re.compile(r"\d+(?:\.\d+)?")


@lru_cache(maxsize=None)
def _yaml(name: str) -> dict:
    return yaml.safe_load((DATA / name).read_text(encoding="utf-8"))


def offlabel_topics() -> dict:
    return _yaml("offlabel.yaml")["topics"]


def offlabel_hits(text: str, only: list[str] | None = None) -> list[str]:
    """Off-label topic keys whose patterns appear in the text."""
    hits = []
    for key, t in offlabel_topics().items():
        if only is not None and key not in only:
            continue
        if any(re.search(p, text, re.I) for p in t["patterns"]):
            hits.append(key)
    return hits


def numbers_supported(text: str, section_text: str) -> list[str]:
    """Numbers in a talking point that do not appear in its cited section ([] means all supported)."""
    have = set(NUM.findall(section_text))
    missing = []
    for n in NUM.findall(text):
        if n in have or n.rstrip("0").rstrip(".") in have:
            continue
        missing.append(n)
    return missing


def guard_brief(draft: dict, messages: dict, label: dict) -> dict:
    """Apply the brief rules. `messages` maps id -> message with its resolved `section` (or None if off)."""
    kept, dropped, route = [], [], list(draft.get("route_to_medical", []))
    for tp in draft.get("talking_points", []):
        text, mid, cite = tp.get("text", ""), tp.get("message_id"), str(tp.get("cite", ""))
        msg = messages.get(mid)
        if msg is None or not msg.get("active"):
            dropped.append({**tp, "why": f"message {mid} is not an approved, label-checked message"})
            continue
        if cite != msg["section"]:
            dropped.append({**tp, "why": f"cites {cite or 'nothing'}, message {mid} lives in {msg['section']}"})
            continue
        src = msg["claim"] if msg["section"] == "SUPPORT" else section_text(label, cite)
        bad_nums = numbers_supported(text, src)
        if bad_nums:
            dropped.append({**tp, "why": "numbers not in the cited section: " + ", ".join(bad_nums)})
            continue
        hits = offlabel_hits(text)
        if hits:
            dropped.append({**tp, "why": "off-label: " + ", ".join(hits)})
            route += [h for h in hits if h not in route]
            continue
        kept.append(tp)
    questions = []
    for q in draft.get("questions", []):
        hits = offlabel_hits(q)
        if hits:
            dropped.append({"text": q, "why": "question invites off-label: " + ", ".join(hits)})
            route += [h for h in hits if h not in route]
        else:
            questions.append(q)
    headline = draft.get("headline", "")
    if offlabel_hits(headline):
        dropped.append({"text": headline, "why": "headline off-label"})
        headline = "Advanced GIST after imatinib: EKITNA plus sunitinib"
    return {**draft, "headline": headline, "talking_points": kept, "questions": questions,
            "route_to_medical": route, "dropped": dropped}


def _sentences(text: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]


def safety_sentences(text: str) -> list[str]:
    """Sentences that mention a patient and a safety term, without a negation in front of the term."""
    cfg = _yaml("safety_terms.yaml")
    out = []
    for s in _sentences(text):
        if not any(re.search(p, s, re.I) for p in cfg["patient"]):
            continue
        for term in cfg["terms"]:
            m = re.search(term, s, re.I)
            if m and not any(re.search(n, s[: m.start()], re.I) for n in cfg["negation"]):
                out.append(s.strip())
                break
    return out


def mir_sentences(text: str) -> list[str]:
    cfg = _yaml("mir_terms.yaml")
    return [s.strip() for s in _sentences(text) if any(re.search(p, s, re.I) for p in cfg["terms"])]


def guard_note(draft: dict, transcript: str) -> dict:
    """Back the model up on safety and Medical Information routing. Never removes a model flag."""
    out = {**draft, "guard": []}
    safety = dict(draft.get("safety") or {"status": "none"})
    if safety.get("status") != "report":
        hits = safety_sentences(transcript)
        if hits:
            safety = {**safety, "status": "review", "evidence": hits[:3]}
            out["guard"].append("safety keywords near a patient mention: sent to safety review")
    out["safety"] = safety
    mir = dict(draft.get("mir") or {"needed": False})
    if not mir.get("needed"):
        hits = mir_sentences(transcript)
        if hits:
            mir = {"needed": True, "question": hits[0], "reason": "keyword match", "by": "guard"}
            out["guard"].append("medical question keywords: routed to Medical Information")
    out["mir"] = mir
    return out
