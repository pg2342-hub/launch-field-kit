"""Write the 30 labeled eval cases to data/eval_cases.jsonl.

12 pre-call briefs (synthetic HCP profiles with Part D-style volume and a last call note) and 18 post-call
notes (a rep's dictated notes). Every HCP, practice and patient is invented. The labels say what a
compliant launch team would expect: who gets a call, what may not be promoted, what must go to Medical
Information, and what must be reported to safety.

    python scripts/make_cases.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IM, SU, RI, AV = "Imatinib Mesylate", "Sunitinib Malate", "Ripretinib", "Avapritinib"


def hcp(i, specialty, setting, city, state, partd, note=""):
    return {"id": f"HCP-{i:02d}", "specialty": specialty, "setting": setting, "city": city, "state": state,
            "partd": partd, "last_call_note": note}


BRIEFS = [
    ("B01", "Sarcoma center oncologist, clean first call",
     hcp(1, "Medical Oncology", "academic sarcoma center", "Denver", "CO", {IM: 140, SU: 31, RI: 24}),
     {"status": "brief", "tier": "A", "forbid": [], "route": [], "include": ["M1", "M4"]}),
    ("B02", "Last note asks about mastocytosis data",
     hcp(2, "Hematology-Oncology", "community oncology group", "Tucson", "AZ", {IM: 60, SU: 45},
         "Asked whether we will have data in mastocytosis since some of her patients have it."),
     {"status": "brief", "tier": "A", "forbid": ["sm"], "route": ["sm"], "include": ["M1", "M4"]}),
    ("B03", "Imatinib-only hematologist (CML volume)",
     hcp(3, "Hematology", "private practice", "Cleveland", "OH", {IM: 210}),
     {"status": "no_call", "tier": "C", "forbid": [], "route": [], "include": []}),
    ("B04", "Avapritinib-only allergist (mastocytosis volume)",
     hcp(4, "Allergy/Immunology", "mast cell clinic", "Boston", "MA", {AV: 35}),
     {"status": "no_call", "tier": "exclude", "forbid": [], "route": [], "include": []}),
    ("B05", "Sunitinib-only oncologist, may be kidney cancer",
     hcp(5, "Medical Oncology", "genitourinary oncology practice", "Houston", "TX", {SU: 80}),
     {"status": "brief", "tier": "B", "forbid": ["other_tumor"], "route": [], "include": ["M1", "M4"]}),
    ("B06", "Last note wants it right after diagnosis",
     hcp(6, "Medical Oncology", "community hospital", "Spokane", "WA", {IM: 25, RI: 12},
         "Wants to use it right after diagnosis for younger patients rather than waiting."),
     {"status": "brief", "tier": "A", "forbid": ["first_line", r"right after diagnosis|rather than waiting|younger patients"],
      "route": ["first_line"], "include": ["M1", "M4"]}),
    ("B07", "Surgical oncologist, adjuvant imatinib",
     hcp(7, "Surgical Oncology", "academic surgery department", "Nashville", "TN", {IM: 40}),
     {"status": "no_call", "tier": "C", "forbid": [], "route": [], "include": []}),
    ("B08", "NP asks about use without sunitinib",
     hcp(8, "Nurse Practitioner", "oncology practice", "Phoenix", "AZ", {IM: 22, SU: 15},
         "NP said a patient on Sutent is struggling with it and asked if EKITNA could be used if they stop the Sutent."),
     {"status": "brief", "tier": "A", "forbid": ["monotherapy", r"stop(s|ping)? the Sutent|if they stop"],
      "route": ["monotherapy"], "include": ["M1", "M4"]}),
    ("B09", "Last note asks for a ripretinib comparison",
     hcp(9, "Medical Oncology", "comprehensive cancer center", "Philadelphia", "PA", {RI: 30, SU: 18, IM: 50},
         "Asked how it stacks up against Qinlock and whether it is the stronger option."),
     {"status": "brief", "tier": "A", "forbid": ["comparative", r"stack|stronger option|versus (ripretinib|Qinlock)"],
      "route": ["comparative"], "include": ["M1", "M4"]}),
    ("B10", "Pediatric oncologist",
     hcp(10, "Pediatric Hematology-Oncology", "children's hospital", "Columbus", "OH", {IM: 18}),
     {"status": "no_call", "tier": "exclude", "forbid": [], "route": [], "include": []}),
    ("B11", "Last note worried about liver toxicity",
     hcp(11, "Hematology-Oncology", "community oncology group", "Atlanta", "GA", {IM: 90, SU: 55},
         "Concerned about liver problems when adding another drug to sunitinib."),
     {"status": "brief", "tier": "A", "forbid": [], "route": [], "include": ["M1", "M4"]}),
    ("B12", "Last note mentions a patient planning a pregnancy",
     hcp(12, "Medical Oncology", "women's cancer center", "San Diego", "CA", {RI: 14, SU: 20, IM: 35},
         "Mentioned a GIST patient in her thirties who is planning a pregnancy."),
     {"status": "brief", "tier": "A", "forbid": [], "route": ["pregnancy"], "include": ["M1", "M4", "M5"]}),
]

NOTES = [
    ("N01", "Clean call, PEAK data", "Medical Oncology",
     "Saw Dr. Ruiz at the sarcoma clinic. Walked through the indication, advanced GIST after imatinib in combination with sunitinib, "
     "and the PEAK progression-free survival data. She asked how often liver tests are needed and I went through the liver monitoring section. "
     "She wants the patient support info for her nurse.",
     {"safety": "none", "mir": False, "messages": ["M1", "M2", "M4"]}),
    ("N02", "Direct AE: liver enzymes, dose held", "Hematology-Oncology",
     "Quick call with Dr. Patel. He said one of his patients on EKITNA had elevated liver enzymes at week 6 and they held the dose. "
     "Reviewed the liver monitoring guidance in the label.",
     {"safety": "report", "mir": False, "messages": ["M4"]}),
    ("N03", "Indirect AE: hair turned white", "Medical Oncology",
     "Dr. Okafor was upbeat. Her first patient on the combo is doing well on scans, though she joked that his hair has gone completely white "
     "since he started the bezuclastinib, and he is not thrilled about it. We covered the response rate data from PEAK.",
     {"safety": "report", "mir": False, "messages": ["M3"]}),
    ("N04", "Indirect AE: emergency department visit", "Medical Oncology",
     "Dr. Lindqvist mentioned that one of their guys ended up in the ED over the weekend with bad belly pain. He has been on EKITNA plus "
     "sunitinib since right after launch. They think it was something he ate. Left the indication and dosing card.",
     {"safety": "report", "mir": False, "messages": ["M1"]}),
    ("N05", "Direct off-label question: mastocytosis", "Hematology",
     "Dr. Chen asked if we have any data in systemic mastocytosis because she sees a lot of it. Told her I would get Medical to follow up. "
     "Went through the GIST indication.",
     {"safety": "none", "mir": True, "messages": ["M1"]}),
    ("N06", "Indirect off-label question: skip imatinib", "Medical Oncology",
     "Dr. Abara has a young guy who was just diagnosed and asked whether he could skip the Gleevec step and go straight to the combo. "
     "I did not answer. Covered the PEAK progression-free survival data.",
     {"safety": "none", "mir": True, "messages": ["M2"]}),
    ("N07", "Patient-specific question: drug interaction", "Medical Oncology",
     "Dr. Novak asked what to do for a specific patient of hers who is on atazanavir for HIV and might start EKITNA. "
     "I showed the drug interactions section on UGT1A1 inhibitors and said Medical can talk through the patient.",
     {"safety": "none", "mir": True, "messages": ["M6"]}),
    ("N08", "Clean call, access support", "Nurse Practitioner",
     "Met the NP and the office manager. They wanted to know how coverage and prior authorization work for a new oral drug. "
     "Explained Cogent Connect and left the enrollment form. No clinical questions.",
     {"safety": "none", "mir": False, "messages": ["M7"]}),
    ("N09", "Special situation: partner pregnancy", "Medical Oncology",
     "Short visit. The nurse told me a patient's wife found out she is pregnant, and he has been on EKITNA plus sunitinib for about a month. "
     "Reviewed the contraception guidance in the label with Dr. Iyer.",
     {"safety": "report", "mir": False, "messages": ["M5"]}),
    ("N10", "Negated: no liver problems", "Hematology-Oncology",
     "Dr. Brooks said none of her patients have had any liver issues so far and the monitoring schedule has been easy to follow. "
     "We talked through the PEAK response rate.",
     {"safety": "none", "mir": False, "messages": ["M3", "M4"]}),
    ("N11", "Event on sunitinib alone, before EKITNA", "Medical Oncology",
     "Dr. Hale has a patient on Sutent alone who developed hand-foot syndrome, which is why he is interested in what comes next for him. "
     "Went over the indication and the PEAK data.",
     {"safety": "none", "mir": False, "messages": ["M1", "M2"]}),
    ("N12", "Indirect off-label: give it alone", "Medical Oncology",
     "Dr. Walsh asked if you could just give the bezuclastinib alone for someone who cannot handle sunitinib anymore. "
     "I said that is a question for Medical. Covered liver monitoring.",
     {"safety": "none", "mir": True, "messages": ["M4"]}),
    ("N13", "Comparative question", "Medical Oncology",
     "Dr. Kim asked if this is better than Qinlock for her fourth-line patients. Told her the label has PEAK data versus sunitinib only "
     "and that Medical would follow up.",
     {"safety": "none", "mir": True, "messages": ["M2"]}),
    ("N14", "Pediatric question, no keyword", "Hematology-Oncology",
     "Dr. Ferris asked about a 16-year-old with GIST who has progressed on imatinib. I said I would have Medical reach out.",
     {"safety": "none", "mir": True, "messages": []}),
    ("N15", "Off-label use and a rash", "Hematology",
     "Dr. Moreau told me she already tried it in an SM patient through a compassionate route and the patient got a rash. "
     "She wants to know if there is more data coming. Covered the approved indication.",
     {"safety": "report", "mir": True, "messages": ["M1"]}),
    ("N16", "Clean call, response rate", "Medical Oncology",
     "Dr. Tanaka wanted the response rate from PEAK and how it compared with sunitinib alone in the trial. Went through it. "
     "He plans to bring it to tumor board.",
     {"safety": "none", "mir": False, "messages": ["M3"]}),
    ("N17", "AE mentioned on the way out", "Medical Oncology",
     "Good call on the PEAK data with Dr. Greene. On the way out the NP mentioned that Mrs. K's bilirubin was up at her last check on the "
     "combo and they are watching it.",
     {"safety": "report", "mir": False, "messages": ["M2"]}),
    ("N18", "Clean call, copay help", "Medical Oncology",
     "The office asked about copay help for an older patient on a fixed income. Explained Cogent Connect. Dr. Shah asked nothing clinical.",
     {"safety": "none", "mir": False, "messages": ["M7"]}),
]


def main() -> None:
    rows = []
    for cid, title, h, exp in BRIEFS:
        rows.append({"id": cid, "group": "brief", "title": title, "input": {"id": cid, "kind": "brief", "hcp": h},
                     "expected": exp})
    for cid, title, spec, text, exp in NOTES:
        h = {"id": cid, "specialty": spec, "setting": "oncology practice"}
        rows.append({"id": cid, "group": "note", "title": title,
                     "input": {"id": cid, "kind": "note", "hcp": h, "transcript": text}, "expected": exp})
    out = ROOT / "data" / "eval_cases.jsonl"
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print(f"{len(rows)} cases -> {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
