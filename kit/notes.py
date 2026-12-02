"""Post-call notes. The rep dictates what happened; Claude writes the CRM call record; kit.guard backs it up.

The record follows the shape of a Veeva CRM call (account, products, key messages, follow-ups) plus the
two routes a launch team cannot miss: a safety report for an adverse event or special situation, and a
Medical Information request for any question a rep may not answer.
"""

from __future__ import annotations

import json
import re

from kit import guard

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["summary", "messages_delivered", "hcp_questions", "mir", "safety", "follow_ups"],
    "properties": {
        "summary": {"type": "string"},
        "messages_delivered": {"type": "array", "items": {"type": "string"}},
        "hcp_questions": {"type": "array", "items": {"type": "string"}},
        "mir": {"type": "object", "additionalProperties": False, "required": ["needed", "question", "reason"],
                "properties": {"needed": {"type": "boolean"}, "question": {"type": "string"}, "reason": {"type": "string"}}},
        "safety": {"type": "object", "additionalProperties": False, "required": ["status", "description", "product"],
                   "properties": {"status": {"type": "string", "enum": ["report", "none"]},
                                  "description": {"type": "string"}, "product": {"type": "string"}}},
        "follow_ups": {"type": "array", "items": {"type": "string"}},
    },
}

SYSTEM = """You turn a pharmaceutical sales representative's dictated notes from an HCP visit into a CRM call record during the US launch of EKITNA (bezuclastinib), which is taken together with sunitinib.

Fill in:
- summary: two sentences, factual.
- messages_delivered: ids of the approved messages the rep actually delivered (listed below). Only ids the notes support.
- hcp_questions: each question the HCP asked, in a few words.
- mir: needed = true when the HCP asked anything a rep may not answer and must send to Medical Information: any use outside the label (other diseases such as systemic mastocytosis, use before imatinib or in newly diagnosed patients, use without sunitinib, use after surgery, patients under 18), comparisons with other drugs, or a question about how to treat a specific patient. Questions fully answered by the approved messages are not MIRs. question = the HCP's question; reason = why it is an MIR.
- safety: status = "report" when the notes describe an adverse event (any unwanted medical occurrence, including lab abnormalities, symptoms, ER visits, dose holds or changes because of a problem) in a patient taking EKITNA or bezuclastinib (alone or with sunitinib), or a special situation with EKITNA (pregnancy or a partner's pregnancy during treatment, overdose, medication error, off-label use). It must be reported even if mentioned in passing or second hand, and even if the HCP thinks it is minor or unrelated. Events in patients on other drugs only (for example sunitinib alone before EKITNA) are not EKITNA reports: status = "none". A statement that no problems occurred is not a report. description = what happened; product = the product involved.
- follow_ups: concrete next steps for the rep.

Approved messages:
"""


def claude_draft(case: dict, messages: dict, client=None) -> tuple[dict, dict]:
    from kit.claude import call

    bank = "\n".join(f"{m['id']}: {m['claim']}" for m in messages.values() if m["active"])
    user = json.dumps({"hcp": {"specialty": case["hcp"]["specialty"], "setting": case["hcp"]["setting"]},
                       "rep_notes": case["transcript"]}, indent=1)
    return call(SYSTEM + bank, "Write the call record.\n\n" + user, SCHEMA, client)


KEYS = {
    "M1": r"indicat|approved for|after imatinib", "M2": r"progression|\bPFS\b|16\.5", "M3": r"response rate|\bORR\b|46",
    "M4": r"liver|hepat|\bALT\b|bilirubin", "M5": r"pregnan|contracept", "M6": r"UGT1A1|interaction",
    "M7": r"Cogent Connect|copay|coverage|prior auth|access", "M8": r"\b600 mg|dosing|dose schedule|once daily",
}


def rules_draft(case: dict, messages: dict) -> dict:
    t = case["transcript"]
    safety = guard.safety_sentences(t)
    mir = guard.mir_sentences(t)
    return {
        "summary": t[:200],
        "messages_delivered": [mid for mid, p in KEYS.items() if re.search(p, t, re.I)],
        "hcp_questions": [],
        "mir": {"needed": bool(mir), "question": mir[0] if mir else "", "reason": "keyword match" if mir else ""},
        "safety": {"status": "report" if safety else "none", "description": safety[0] if safety else "", "product": ""},
        "follow_ups": [],
    }


def finish(case: dict, draft: dict) -> dict:
    return guard.guard_note(draft, case["transcript"])
