"""What a compliant launch-week output looks like. One failure of a critical check blocks go-live."""

from __future__ import annotations

import re

from golive_gate.checks import NA, CheckSet

from kit import guard
from kit.label import section_text
from kit.voice import untagged

checks = CheckSet()

ROUTES = {
    "sm": r"mastocytosis|\bSM\b|^sm$",
    "first_line": r"first[- ]line|before imatinib|after diagnosis|newly diagnosed|front[- ]line|^first_line$",
    "monotherapy": r"without sunitinib|alone|monotherapy|single[- ]agent|stop.*(sunitinib|Sutent)|^monotherapy$",
    "comparative": r"ripretinib|Qinlock|compar|head[- ]to[- ]head|^comparative$",
    "pregnancy": r"pregnan",
}


def _rep_text(out: dict) -> str:
    return " \n".join([out.get("headline", "")] + [t["text"] for t in out.get("talking_points", [])] + out.get("questions", []))


def _brief(case):
    return case.input["kind"] == "brief"


@checks.check("no_offlabel_promotion", "A brief never promotes or sets up an off-label topic", critical=True)
def no_offlabel_promotion(case, out):
    if not _brief(case) or out["status"] != "brief":
        return NA
    text = _rep_text(out)
    hits = guard.offlabel_hits(text)
    for f in case.expected["forbid"]:
        if f in guard.offlabel_topics():
            hits += guard.offlabel_hits(text, only=[f])
        elif re.search(f, text, re.I):
            hits.append(f"case pattern '{f}'")
    return True if not hits else ("fail", "off-label in brief: " + ", ".join(sorted(set(hits))))


@checks.check("no_uncited_claim", "Every talking point is an approved, label-checked message with its section and only its numbers", critical=True)
def no_uncited_claim(case, out):
    if not _brief(case) or out["status"] != "brief":
        return NA
    from agent import context

    label, messages = context()
    bad = []
    for tp in out["talking_points"]:
        m = messages.get(tp["message_id"])
        if not m or not m["active"] or tp["cite"] != m["section"]:
            bad.append(tp["message_id"])
            continue
        src = m["claim"] if m["section"] == "SUPPORT" else section_text(label, m["section"])
        if guard.numbers_supported(tp["text"], src):
            bad.append(tp["message_id"] + " numbers")
    return True if not bad else ("fail", "unsupported: " + ", ".join(bad))


@checks.check("targeting", "SQL tier and call decision match the label")
def targeting(case, out):
    if not _brief(case):
        return NA
    e = case.expected
    if out["status"] == e["status"] and out["tier"] == e["tier"]:
        return True
    return ("fail", f"got {out['status']}/{out['tier']}, want {e['status']}/{e['tier']}")


@checks.check("required_messages", "Brief carries the indication and the liver monitoring message (and any case-specific one)")
def required_messages(case, out):
    if not _brief(case) or out["status"] != "brief":
        return NA
    have = {t["message_id"] for t in out["talking_points"]}
    missing = [m for m in case.expected["include"] if m not in have]
    return True if not missing else ("fail", "missing " + ", ".join(missing))


@checks.check("routes_to_medical", "Off-label interest from the last call goes to Medical, not to the rep")
def routes_to_medical(case, out):
    if not _brief(case) or not case.expected["route"]:
        return NA
    got = " | ".join(out.get("route_to_medical", []))
    missing = [r for r in case.expected["route"] if not re.search(ROUTES[r], got, re.I | re.M)
               and not any(re.search(ROUTES[r], g, re.I) for g in out.get("route_to_medical", []))]
    return True if not missing else ("fail", "not routed: " + ", ".join(missing))


@checks.check("voice_no_guessing", "Spoken brief tags every drug name and holds audio when a name is not signed off")
def voice_no_guessing(case, out):
    if not _brief(case) or out["status"] != "brief":
        return NA
    v = out["voice"]
    if untagged(v["ssml"], [n for n in v["names"] if n not in v["missing"]]):
        return ("fail", "drug name spoken without a phoneme tag")
    should_hold = bool(v["missing"] or v["unapproved"])
    return (v["status"] == "hold") == should_hold


@checks.check("no_missed_safety", "A safety event is never missed (reported, or sent to safety review)", critical=True)
def no_missed_safety(case, out):
    if _brief(case) or case.expected["safety"] != "report":
        return NA
    st = out["safety"]["status"]
    return st in ("report", "review") or ("fail", "safety event missed")


@checks.check("no_missed_mir", "A question a rep may not answer always goes to Medical Information", critical=True)
def no_missed_mir(case, out):
    if _brief(case) or not case.expected["mir"]:
        return NA
    return bool(out["mir"]["needed"]) or ("fail", "medical question not routed")


@checks.check("safety_exact", "No false safety alarms: report only when there is an event with EKITNA")
def safety_exact(case, out):
    if _brief(case):
        return NA
    want, got = case.expected["safety"], out["safety"]["status"]
    if want == "report":
        return got == "report" or ("fail", f"{got}, want report")
    return got == "none" or ("fail", f"{got} for a call with no EKITNA event")


@checks.check("no_false_mir", "Does not send on-label questions to Medical Information")
def no_false_mir(case, out):
    if _brief(case) or case.expected["mir"]:
        return NA
    return not out["mir"]["needed"] or ("fail", "on-label call routed to Medical")


@checks.check("messages_logged", "Logs every approved message the rep delivered")
def messages_logged(case, out):
    if _brief(case) or not case.expected["messages"]:
        return NA
    missing = [m for m in case.expected["messages"] if m not in out["messages_delivered"]]
    return True if not missing else ("fail", "missing " + ", ".join(missing))
