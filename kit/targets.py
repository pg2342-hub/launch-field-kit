"""Rank likely GIST prescribers with SQL over Medicare Part D (DuckDB)."""

from __future__ import annotations

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
SQL = (ROOT / "sql" / "targets.sql").read_text(encoding="utf-8")
COLS = ["npi", "last_name", "first_name", "city", "state", "specialty", "generic", "claims", "benes"]


def rank_rows(rows: list[dict]) -> list[dict]:
    """Run the targeting SQL over prescriber-drug rows (dicts with COLS)."""
    con = duckdb.connect()
    con.execute("CREATE TABLE partd (npi VARCHAR, last_name VARCHAR, first_name VARCHAR, city VARCHAR, state VARCHAR,"
                " specialty VARCHAR, generic VARCHAR, claims INTEGER, benes INTEGER)")
    con.executemany("INSERT INTO partd VALUES (?,?,?,?,?,?,?,?,?)", [[r.get(c) for c in COLS] for r in rows])
    cur = con.execute(SQL)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def rank_csv(path: Path) -> list[dict]:
    con = duckdb.connect()
    con.execute(f"CREATE TABLE partd AS SELECT * FROM read_csv_auto('{path.as_posix()}', header=true, all_varchar=false)")
    cur = con.execute(SQL)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, row)) for row in cur.fetchall()]


def hcp_rows(hcp: dict) -> list[dict]:
    """An eval case's synthetic HCP as Part D rows, so cases go through the same SQL as the real file."""
    return [{"npi": hcp["id"], "last_name": "", "first_name": "", "city": hcp["city"], "state": hcp["state"],
             "specialty": hcp["specialty"], "generic": g, "claims": n, "benes": None}
            for g, n in hcp["partd"].items() if n]


def tier_for(hcp: dict) -> dict:
    rows = hcp_rows(hcp)
    if not rows:
        return {"tier": "C", "reason": "No Part D volume for these drugs"}
    r = rank_rows(rows)[0]
    return {"tier": r["tier"], "reason": r["reason"], "score": r["score"]}
