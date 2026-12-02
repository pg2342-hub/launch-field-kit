"""The approved message bank, resolved against the live label.

Each message names a section by title. `resolve` finds that section's number in the parsed label and
switches the message off if the section is missing or no longer contains every phrase the claim rests on.
"""

from __future__ import annotations

from pathlib import Path

import yaml

from kit.label import find_section, section_text

ROOT = Path(__file__).resolve().parent.parent


def raw_messages() -> list[dict]:
    return yaml.safe_load((ROOT / "data" / "messages.yaml").read_text(encoding="utf-8"))["messages"]


def resolve(label: dict) -> dict[str, dict]:
    out = {}
    for m in raw_messages():
        if m["section_title"] == "SUPPORT":
            out[m["id"]] = {**m, "section": "SUPPORT", "active": True, "missing": []}
            continue
        num = find_section(label, m["section_title"])
        text = section_text(label, num) if num else ""
        missing = [p for p in m["label_must_contain"] if p.lower() not in text.lower()]
        out[m["id"]] = {**m, "section": num, "active": bool(num) and not missing,
                        "missing": missing if num else ["section not found"]}
    return out
