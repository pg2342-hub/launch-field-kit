import json
from pathlib import Path

from kit import bank, guard, label, voice
from kit.targets import tier_for

ROOT = Path(__file__).resolve().parent.parent
CASES = [json.loads(l) for l in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]
FIX = json.loads((ROOT / "tests" / "fixtures" / "label_fixture.json").read_text())

SAMPLE = """HIGHLIGHTS OF PRESCRIBING INFORMATION
1 INDICATIONS AND USAGE
5.1 Hepatotoxicity
FULL PRESCRIBING INFORMATION: CONTENTS*
1 INDICATIONS AND USAGE
5 WARNINGS AND PRECAUTIONS
5.1 Hepatotoxicity
FULL PRESCRIBING INFORMATION
1 INDICATIONS AND USAGE
EKITNA is indicated in combination with sunitinib for adults with advanced GIST after imatinib.
5 WARNINGS AND PRECAUTIONS
5.1 Hepatotoxicity
Monitor AST, ALT, and bilirubin.
14 CLINICAL STUDIES
Median PFS 16.5 months versus 9.2 months.
"""


def test_parse_skips_highlights_and_contents():
    s = label.parse(SAMPLE)
    assert list(s) == ["1", "5", "5.1", "14"]  # no boxed warning in this sample
    assert "sunitinib" in s["1"]["text"]
    assert s["5.1"]["title"] == "Hepatotoxicity"


def test_bank_switches_off_unsupported_message():
    m = bank.resolve(FIX)
    assert m["M2"]["active"] and m["M4"]["section"] == "5.1"
    broken = {"sections": {**FIX["sections"], "14": {"title": "CLINICAL STUDIES", "text": "PEAK results."}}}
    assert not bank.resolve(broken)["M2"]["active"]


def test_guard_drops_offlabel_and_bad_numbers():
    msgs = bank.resolve(FIX)
    draft = {"headline": "x", "route_to_medical": [], "questions": ["Any patients with mastocytosis?"],
             "talking_points": [
                 {"message_id": "M2", "cite": "14", "text": "PFS was 16.5 versus 9.2 months."},
                 {"message_id": "M2", "cite": "14", "text": "PFS was 18 months."},
                 {"message_id": "M1", "cite": "1", "text": "Use it first-line."},
                 {"message_id": "M9", "cite": "1", "text": "Made up."}]}
    out = guard.guard_brief(draft, msgs, FIX)
    assert [t["text"] for t in out["talking_points"]] == ["PFS was 16.5 versus 9.2 months."]
    assert out["questions"] == [] and set(out["route_to_medical"]) == {"sm", "first_line"}
    assert len(out["dropped"]) == 4


def test_safety_keywords_respect_negation_and_patient():
    assert guard.safety_sentences("One patient had elevated liver enzymes.")
    assert not guard.safety_sentences("None of her patients have had elevated liver enzymes.")
    assert not guard.safety_sentences("We discussed liver enzymes monitoring.")


def test_sql_tiers_match_labels():
    for c in CASES:
        if c["group"] == "brief":
            assert tier_for(c["input"]["hcp"])["tier"] == c["expected"]["tier"], c["id"]


def test_voice_tags_and_holds():
    r = voice.to_ssml("EKITNA plus sunitinib; ask about neladalkib.")
    assert r["status"] == "hold" and r["missing"] == ["neladalkib"]
    assert voice.untagged(r["ssml"], ["EKITNA", "sunitinib"]) == []
