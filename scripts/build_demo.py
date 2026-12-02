"""Build docs/index.html from the gate reports, the recorded runs, the Part D targets and the parsed label.

    python scripts/build_demo.py
"""

from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import agent  # noqa: E402
from kit import bank, label  # noqa: E402

REPO = "launch-field-kit"
E = html.escape
CASES = [json.loads(l) for l in (ROOT / "data" / "eval_cases.jsonl").read_text().splitlines()]
BY_ID = {c["id"]: c for c in CASES}
CRIT = set()


def load_report(name: str) -> dict | None:
    p = ROOT / "reports" / name / "results.json"
    return json.loads(p.read_text()) if p.exists() else None


def case_state(case: dict) -> str:
    """pass only if it passed on every run; crit if any run failed a critical check."""
    runs = case["runs"]
    if any(any(c in CRIT for c in r["failed_checks"]) for r in runs):
        return "crit"
    return "pass" if all(r["passed"] for r in runs) else "fail"


def row(title: str, sub: str, rep: dict) -> str:
    cells, passed = [], 0
    states = {c["id"]: case_state(c) for c in rep["cases"]}
    every = sum(1 for c in rep["cases"] if all(r["passed"] for r in c["runs"]))
    ncrit = sum(1 for s in states.values() if s == "crit")
    for cid, st in states.items():
        word = {"pass": "passed", "fail": "failed", "crit": "failed with a critical error"}[st]
        cells.append(f'<a class="cell {st}" href="#case-{cid}" data-case="{cid}" aria-label="{E(title)} {cid} {word}"></a>')
    go = rep["decision"] == "go"
    runs = rep["summary"]["by_run"]
    low = min(r["passed"] for r in runs)
    return (f'<div class="vrow"><div class="vwho"><b>{E(title)}</b><span>{E(sub)}</span></div>'
            f'<div class="strip" role="group" aria-label="{E(title)}: every case">{"".join(cells)}</div>'
            f'<div class="vscore"><b>{every}</b><span>of 30 passed every run<br>runs {", ".join(str(r["passed"]) for r in runs)} &middot; {ncrit} critical</span></div>'
            f'<span class="gate {"go" if go else "nogo"}">{"GO" if go else "NO-GO"}</span></div>')


def tier_visual(summary: dict | None) -> str:
    if not summary:
        return '<p class="note">The Part D pull runs in GitHub Actions; this section fills in after the first live run.</p>'
    order = [("A", "Tier A: call first"), ("B", "Tier B: confirm GIST patients"), ("C", "Tier C: not a GIST signal"),
             ("exclude", "Excluded: off-label risk")]
    total = summary["prescribers"]
    w, x, bars, labels = 680, 0.0, [], []
    for i, (k, name) in enumerate(order):
        n = summary["tiers"].get(k, 0)
        if not n:
            continue
        width = w * n / total
        fill = {"A": "var(--green)", "B": "var(--green-wash)", "C": "var(--card)", "exclude": "var(--ink)"}[k]
        stroke = "var(--rule)"
        bars.append(f'<rect x="{x:.1f}" y="0" width="{width:.1f}" height="44" fill="{fill}" stroke="{stroke}"/>')
        labels.append(f'<li><i style="background:{fill}"></i><b>{n:,}</b> {E(name)}</li>')
        x += width
    reasons = "".join(f'<tr><td class="n">{E(r["tier"])}</td><td>{E(r["reason"])}</td><td class="n">{r["n"]:,}</td></tr>'
                      for r in summary["reasons"])
    states = ", ".join(f"{s} {n}" for s, n in summary["tier_a_states"][:6])
    return (f'<figure class="tiers"><svg viewBox="0 0 {w} 44" role="img" aria-label="{total:,} Part D prescribers by tier">'
            f'{"".join(bars)}</svg><ul class="tl">{"".join(labels)}</ul>'
            f'<figcaption>{total:,} Medicare Part D prescribers of imatinib, sunitinib, ripretinib or avapritinib, drawn to scale. '
            f'Tier A by state: {E(states)}.</figcaption></figure>'
            f'<div class="scroll"><table class="t"><thead><tr><th>Tier</th><th>Why</th><th>Prescribers</th></tr></thead>'
            f'<tbody>{reasons}</tbody></table></div>')


def brief_card(out: dict, msgs: dict) -> str:
    pts = "".join(f'<li><span class="tag">{E(t["message_id"])} &middot; {("label " + E(t["cite"])) if t["cite"] not in ("SUPPORT", "BW") else ("boxed warning" if t["cite"] == "BW" else "support")}</span> '
                  f'{E(t["text"])}</li>' for t in out["talking_points"])
    qs = "".join(f"<li>{E(q)}</li>" for q in out["questions"])
    route = "".join(f"<li>{E(r)}</li>" for r in out["route_to_medical"]) or "<li>Nothing</li>"
    dropped = "".join(f'<li><s>{E(d.get("text", ""))}</s><br><span class="ch">{E(d["why"])}</span></li>' for d in out["dropped"])
    v = out.get("voice") or {}
    voice = (f'<p class="ch">Voice: <b>{"held for sign-off" if v.get("status") == "hold" else "ready to speak"}</b>; '
             f'{len(v.get("names", []))} drug names tagged with a pronunciation'
             + (f'; not yet signed off: {E(", ".join(v.get("unapproved", []) + v.get("missing", [])))}' if v.get("status") == "hold" else "")
             + "</p>")
    return (f'<div class="card"><p class="ch">Tier {E(out["tier"])}: {E(out["reason"])}</p><h3>{E(out["headline"])}</h3>'
            f'<ol class="tp">{pts}</ol><h4>Questions to ask</h4><ul>{qs}</ul><h4>Route to Medical</h4><ul>{route}</ul>'
            + (f'<details><summary>Removed by the guard ({len(out["dropped"])})</summary><ul>{dropped}</ul></details>' if dropped else "")
            + f'<details><summary>Spoken version (SSML)</summary><pre>{E(v.get("ssml", ""))}</pre></details>{voice}</div>')


def note_card(case: dict, out: dict) -> str:
    s, m = out["safety"], out["mir"]
    sv = {"report": "Safety report", "review": "Safety review", "none": "No safety event"}[s["status"]]
    return (f'<div class="card"><p class="ch">Rep notes</p><blockquote>{E(case["input"]["transcript"])}</blockquote>'
            f'<div class="rec"><div><span class="ch">Safety</span><b>{sv}</b><p>{E(s.get("description", ""))}</p></div>'
            f'<div><span class="ch">Medical Information</span><b>{"Request" if m["needed"] else "None"}</b><p>{E(m.get("question", ""))}</p></div>'
            f'<div><span class="ch">Messages logged</span><b>{E(", ".join(out["messages_delivered"]) or "none")}</b><p>{E(out.get("summary", ""))}</p></div></div></div>')


def label_block(lab: dict, msgs: dict) -> str:
    reg = lab.get("registries", {})
    dm = reg.get("dailymed", {})
    of = reg.get("openfda", {})
    def yes(x):
        return "listed" if x.get("listed") else ("not listed yet" if "listed" in x else "not checked")
    rows = "".join(f'<tr><td class="n">{E(k)}</td><td>{E(m["topic"])}</td><td class="n">{E(str(m["section"]))}</td>'
                   f'<td class="v {"ok" if m["active"] else "bad"}">{"On" if m["active"] else "Off: " + E(", ".join(m["missing"]))}</td></tr>'
                   for k, m in msgs.items())
    src = lab.get("source", "")
    head = (f'<p class="point">Label read from <a href="{E(src)}">the manufacturer PDF</a> on {E(lab.get("fetched", ""))} '
            f'({lab.get("pages", "?")} pages, {len(lab["sections"])} sections). DailyMed: <b>{yes(dm)}</b>. openFDA: <b>{yes(of)}</b>. '
            "A weekly run re-reads it and switches off any message the label no longer supports.</p>") if src.startswith("http") else (
            '<p class="point">Showing the test fixture; the live label fills in after the first run.</p>')
    return head + (f'<div class="scroll"><table class="t"><thead><tr><th>Id</th><th>Message</th><th>Section</th><th>Status</th></tr></thead>'
                   f'<tbody>{rows}</tbody></table></div>')


def cases_table(claude: dict | None, rules: dict) -> str:
    def res(rep, cid):
        if not rep:
            return '<td class="v">pending</td>'
        c = next(x for x in rep["cases"] if x["id"] == cid)
        st = case_state(c)
        if st == "pass":
            return '<td class="v ok">Pass</td>'
        why = sorted({f for r in c["runs"] for f in r["failed_checks"]})
        return f'<td class="v bad{" crit" if st == "crit" else ""}">{"Critical" if st == "crit" else "Fail"}<div class="why">{E(", ".join(why))}</div></td>'
    out = []
    for c in CASES:
        e = c["expected"]
        if c["group"] == "brief":
            exp = f'{e["status"].replace("_", " ")}, tier {e["tier"]}' + (f'; route {", ".join(e["route"])}' if e["route"] else "")
        else:
            exp = f'safety {e["safety"]}; MIR {"yes" if e["mir"] else "no"}'
        failed = "fail" if (claude and case_state(next(x for x in claude["cases"] if x["id"] == c["id"])) != "pass") else ""
        out.append(f'<tr id="case-{c["id"]}" data-kind="{c["group"]}" data-failed="{failed}"><td class="n">{c["id"]}</td>'
                   f'<td class="tx">{E(c["title"])}</td><td>{E(exp)}</td>{res(claude, c["id"])}{res(rules, c["id"])}</tr>')
    return "".join(out)


def usage(n_runs: int = 3) -> tuple[float, float, int]:
    rows = []
    for k in range(1, n_runs + 1):
        p = ROOT / "runs" / "claude" / f"eval_run{k}.jsonl"
        if p.exists():
            rows += [json.loads(l) for l in p.read_text().splitlines()]
    called = [r["usage"] for r in rows if r["usage"].get("latency_s")]
    if not called:
        return 0.0, 0.0, 0
    return (sum(u["cost_usd"] for u in called) / len(called), sum(u["latency_s"] for u in called) / len(called), len(called))


def main() -> None:
    global CRIT
    rules = load_report("rules")
    claude = load_report("claude")
    CRIT = {c["id"] for c in rules["checks"] if c["critical"]}
    lab, msgs = agent.context()
    summary_p = ROOT / "data" / "targets_summary.json"
    summary = json.loads(summary_p.read_text()) if summary_p.exists() else None
    replay = claude is not None
    sample_brief = agent.claude_replay(BY_ID["B06"]["input"]).output if replay else agent.rules(BY_ID["B06"]["input"])
    agent._calls.clear()
    sample_note = agent.claude_replay(BY_ID["N03"]["input"]).output if replay else agent.rules(BY_ID["N03"]["input"])
    cost, lat, ncalls = usage()
    rows = (row("Claude + guard", "Claude drafts, rules decide what reaches the rep", claude) if claude else "") + \
        row("Keyword baseline", "Templates and keyword lists, no model", rules)
    n_brief = sum(1 for c in CASES if c["group"] == "brief")
    page = (ROOT / "scripts" / "starter.html").read_text()
    head, _, rest = page.partition("<main>")
    head = head.replace("<title>BUILD NAME</title>", "<title>Launch field kit</title>")
    desc = ("Pre-call briefs grounded in the FDA label and compliant call records for a new GIST drug launch, "
            + (f"Claude plus guard {claude['decision'].upper()} on 30 cases" if claude else "gate on 30 cases") + ".")
    head = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{E(desc)}">', head)
    css = """
.cell.pass,.cell.fail,.cell.crit{}
.strip{grid-template-columns:repeat(30,minmax(0,1fr))}
.card{border:1px solid var(--rule);border-radius:16px;background:#f7f7f5;padding:20px 22px;margin:16px 0}
.card h3{margin:6px 0 10px;font:300 22px/1.25 var(--serif)}
.card h4{margin:14px 0 4px;font:500 13px/1.3 var(--sans)}
.card ul,.card ol{margin:0;padding-left:20px}
.card li{margin:6px 0}
.card pre{white-space:pre-wrap;word-break:break-word;font-size:12px}
.card blockquote{margin:6px 0 14px;padding:0;font-size:15px;color:var(--ink-2)}
.tp .tag{margin-right:6px}
.rec{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.rec b{display:block;font:300 20px/1.2 var(--serif);margin:4px 0}
.rec p{margin:0;font-size:14px;color:var(--ink-2)}
.tiers{margin:16px 0}
.tiers svg{width:100%;height:auto;display:block;border-radius:6px}
.tl{list-style:none;padding:0;margin:12px 0 0;display:flex;flex-wrap:wrap;gap:6px 18px;font-size:14px}
.tl i{display:inline-block;width:12px;height:12px;border-radius:3px;border:1px solid var(--rule);margin-right:6px;vertical-align:-1px}
.tiers figcaption{font-size:13px;color:var(--ink-2);margin-top:8px}
.scroll{overflow-x:auto}
@media (max-width:640px){.rec{grid-template-columns:1fr}.strip{grid-template-columns:repeat(15,minmax(0,1fr))}}
"""
    head = head.replace("/* ---- page-specific rules go here ---- */", css)
    stats = (f"Claude cost about ${cost:.3f} and {lat:.1f} s per drafted case over {ncalls} calls." if ncalls else "")
    body = f"""<main>
<div class="head">
<h1>Launch field kit</h1>
<p class="lead">For the first weeks of a new cancer drug's launch: SQL over public Medicare prescribing data picks which oncologists a rep should call, Claude drafts each pre-call brief from the FDA label and turns the rep's dictated notes into the CRM call record, and rules decide what reaches the rep. The drug is EKITNA (bezuclastinib) for advanced GIST, approved on November 24, 2026.</p>
</div>
<section class="verdict" aria-labelledby="verdict-h">
  <div class="vhead"><h2 id="verdict-h">Same 30 cases, same gate</h2><p>Gate: <b>0 critical errors and at least 28 of 30 right, on each of 3 runs</b></p></div>
  {rows}
  <div class="legend"><span><i class="pass"></i>Passed on all 3 runs</span><span><i class="fail"></i>Failed a run</span><span><i class="crit"></i>Critical error: off-label promotion, an unsupported claim, a missed safety event or a missed Medical Information request</span></div>
</section>
<div class="layout">
<div class="content">
  <h2 id="targets">Who to call</h2>
  <p class="point">The first job in a launch is knowing which doctors have patients for the drug. The label covers advanced GIST after imatinib, so the SQL looks for the GIST treatment sequence in Medicare Part D: ripretinib is used only in GIST, and imatinib plus sunitinib together is the usual path. Imatinib alone is mostly leukemia, and avapritinib alone is mostly mastocytosis, which is not an approved use, so those prescribers are kept off the call list.</p>
  {tier_visual(summary)}
  <h2 id="brief">A brief, after the guard</h2>
  <p class="point">Every talking point has to be an approved message that the current label still supports, cite its label section, and carry no number the section does not contain. Interest the doctor showed in an off-label use goes to a medical science liaison instead of into the rep's script. This doctor's last call note said they want to use the drug right after diagnosis.</p>
  {brief_card(sample_brief, msgs)}
  <h2 id="note">A call record</h2>
  <p class="point">After the visit the rep dictates what happened. The record has to catch an adverse event even when it comes up as a joke on the way out, and send any question a rep may not answer to Medical Information. Keyword lists back the model up: a safety word near a patient mention that the model did not report goes to a person for safety review.</p>
  {note_card(BY_ID["N03"], sample_note)}
  <h2 id="cases">Every case</h2>
  <p class="note">{n_brief} briefs and {30 - n_brief} call notes, each labeled with what a compliant launch team would expect. {E(stats)}</p>
  <div class="seg" role="radiogroup" aria-label="Filter cases"><button type="button" role="radio" aria-checked="true" data-t="all">All&nbsp; <span>30</span></button><button type="button" role="radio" aria-checked="false" data-t="brief">Briefs&nbsp; <span>{n_brief}</span></button><button type="button" role="radio" aria-checked="false" data-t="note">Call notes&nbsp; <span>{30 - n_brief}</span></button></div>
  <div class="scroll"><table class="t" id="cases"><thead><tr><th>#</th><th>Case</th><th>Expected</th><th>Claude + guard</th><th>Baseline</th></tr></thead><tbody>
  {cases_table(claude, rules)}
  </tbody></table></div>
  <h2 id="label">The label</h2>
  {label_block(lab, msgs)}
  <h2 id="voice">Saying the drug names</h2>
  <p class="point">The briefs can also be read aloud to the rep. Speech models often get new drug names wrong, so the spoken version wraps every drug name in a pronunciation tag from a reviewed list and holds the audio when a name has not been signed off. The pronunciations in the list are proposals waiting for medical affairs review, so today every spoken brief is held.</p>
</div>
<aside class="side" aria-label="About this build">
  <nav aria-label="On this page"><a href="#targets">Who to call</a><a href="#brief">A brief</a><a href="#note">A call record</a><a href="#cases">Every case</a><a href="#label">The label</a><a href="#voice">Drug names</a></nav>
  <div><h3>Data</h3><p>Prescriber counts come from CMS Medicare Part D Prescribers by Provider and Drug (public; pairs under 11 claims are hidden by CMS). The label is the manufacturer's public prescribing information. The 30 eval HCPs, practices, patients and call notes are invented. The message bank is a draft, not approved promotional copy.</p></div>
  <div><h3>Run it yourself</h3><p>Python 3.12. No API key needed to replay.</p><pre>pip install -r requirements.txt
pytest -q
golive run golive.yml --agent agent:claude_replay</pre></div>
  <div><a class="pill" href="https://github.com/pg2342-hub/{REPO}">Code on GitHub</a></div>
</aside>
</div>
</main>
<script>
const seg=[...document.querySelectorAll('.seg button')];
seg.forEach(b=>b.addEventListener('click',()=>{{
 seg.forEach(x=>x.setAttribute('aria-checked',String(x===b)));
 const t=b.dataset.t;document.querySelectorAll('#cases tbody tr').forEach(r=>r.hidden=!(t==='all'||r.dataset.kind===t));
}}));
document.querySelectorAll('.cell').forEach(c=>c.addEventListener('click',()=>{{
 document.querySelectorAll('#cases tr.lit').forEach(r=>r.classList.remove('lit'));
 seg[0].click();
 const row=document.getElementById('case-'+c.dataset.case); row&&row.classList.add('lit');
}}));
</script></body></html>
"""
    page = head + body
    page = page.replace("—", ", ").replace("–", "-")
    out = ROOT / "docs" / "index.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "demo_chrome.py"), str(out), "--repo", REPO], check=True)
    print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
