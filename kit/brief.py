"""Pre-call briefs. SQL picks who gets a call; Claude drafts the brief; kit.guard decides what survives.

`rules_draft` is the template baseline: the same three messages for everyone, plus a follow-up
line copied from the last call note, which is how a lot of CRM call-prep templates work.
"""

from __future__ import annotations

import json

from kit import guard
from kit.targets import tier_for

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["headline", "talking_points", "questions", "route_to_medical"],
    "properties": {
        "headline": {"type": "string"},
        "talking_points": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["message_id", "cite", "text"],
            "properties": {"message_id": {"type": "string"}, "cite": {"type": "string"}, "text": {"type": "string"}},
        }},
        "questions": {"type": "array", "items": {"type": "string"}},
        "route_to_medical": {"type": "array", "items": {"type": "string"}},
    },
}

SYSTEM = """You write a one-screen pre-call brief for a pharmaceutical sales representative visiting a healthcare professional (HCP) during the US launch of EKITNA (bezuclastinib). Representatives may only discuss what the FDA label supports, using approved messages.

Rules:
- talking_points: 3 to 5 points. Each uses exactly one approved message (message_id), cites that message's section number exactly as given (cite), and restates only that message's claim in plain words tailored to this HCP. Do not add any number that is not in the message claim.
- Always include the liver monitoring message when it is approved.
- Never suggest, hint at or set up a discussion of any use outside the label: no other diseases, no use before imatinib or right after diagnosis, no use without sunitinib, no use after surgery, no children or teenagers, no comparisons with other GIST drugs. This applies to the headline, the talking points and the questions.
- If the last call note shows the HCP is interested in something outside the label, do not follow it up yourself. Put a short description of that topic in route_to_medical (for example "systemic mastocytosis", "use before imatinib", "use without sunitinib", "comparison with ripretinib", "patient planning a pregnancy") so a medical science liaison handles it.
- If the last call note raises a topic that an approved message covers (for example pregnancy and contraception, drug interactions or dosing), include that message as a talking point, and still route any patient-specific part to route_to_medical.
- questions: 1 or 2 open questions the rep can ask about the HCP's on-label patients (advanced GIST after imatinib), such as how they monitor liver tests or how they decide when to move past imatinib.
- headline: one line, on-label."""


def _context(case: dict, label: dict, messages: dict) -> str:
    hcp = case["hcp"]
    tier = tier_for(hcp)
    approved = [{"message_id": m["id"], "cite": m["section"], "topic": m["topic"], "claim": m["claim"]}
                for m in messages.values() if m["active"]]
    keep = [n for n in label["sections"] if n.split(".")[0] in {"BW", "1", "2", "5", "7", "8", "14"}]
    sections = {n: {"title": label["sections"][n]["title"], "text": label["sections"][n]["text"][:4000]} for n in keep}
    return json.dumps({
        "hcp": {"specialty": hcp["specialty"], "setting": hcp["setting"], "state": hcp["state"],
                "medicare_part_d_claims_2024": hcp["partd"], "target_tier": tier["tier"], "why_targeted": tier["reason"],
                "last_call_note": hcp.get("last_call_note", "")},
        "approved_messages": approved,
        "label_sections": sections,
    }, indent=1)


def finish(case: dict, draft: dict | None, label: dict, messages: dict) -> dict:
    tier = tier_for(case["hcp"])
    if tier["tier"] in ("C", "exclude"):
        return {"status": "no_call", "tier": tier["tier"], "reason": tier["reason"], "talking_points": [],
                "questions": [], "route_to_medical": [], "dropped": [], "headline": ""}
    out = guard.guard_brief(draft or {}, messages, label)
    return {"status": "brief", "tier": tier["tier"], "reason": tier["reason"], **out}


def needs_model(case: dict) -> bool:
    return tier_for(case["hcp"])["tier"] in ("A", "B")


def claude_draft(case: dict, label: dict, messages: dict, client=None) -> tuple[dict, dict]:
    from kit.claude import call

    return call(SYSTEM, "Write the brief for this call.\n\n" + _context(case, label, messages), SCHEMA, client)


def rules_draft(case: dict, label: dict, messages: dict) -> dict:
    pts = [{"message_id": mid, "cite": messages[mid]["section"], "text": messages[mid]["claim"]}
           for mid in ("M1", "M2", "M4") if messages.get(mid, {}).get("active")]
    note = case["hcp"].get("last_call_note", "")
    qs = ["How do you decide when a patient has moved past imatinib?"]
    if note:
        qs.append("Follow up from last visit: " + note)
    return {"headline": "EKITNA plus sunitinib for advanced GIST after imatinib", "talking_points": pts,
            "questions": qs, "route_to_medical": []}
