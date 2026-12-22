"""Answer the fifteen competency questions (whitepaper Appendix G) from the sample graph.

Pass criteria: every question returns at least one row from the governed records alone,
and every table of the schema is needed by at least one question.
Usage: python competency/run_cq.py [--json reports/competency.json]
"""
import argparse, json, re, sqlite3
from pathlib import Path

HERE = Path(__file__).parent
TODAY = "2026-12-22"

CQ = {
 1: ("Official source for a concept, in a scope, today",
     """SELECT s.concept_id, s.scope, s.official_asset_id, c.state FROM concept_scope s
        JOIN certification c ON c.asset_id=s.official_asset_id
        WHERE s.concept_id='active_customer' AND s.scope='finance' AND c.state IN ('Certified','Expiring') AND c.expires>=:today"""),
 2: ("Meaning, unit and definition owner",
     "SELECT c.id, c.definition, c.unit, o.name FROM concept c JOIN owner o ON o.id=c.owner_id WHERE c.id='net_revenue'"),
 3: ("Is it contested, by whom, who resolves",
     "SELECT t.concept_id, t.raised_by, o.name AS resolver FROM contest t JOIN owner o ON o.id=t.resolver_id WHERE t.closed IS NULL"),
 4: ("Trust state now and expiry",
     "SELECT asset_id, version, state, expires FROM certification WHERE asset_id='a-rev'"),
 5: ("Which version replaced this one, since when",
     "SELECT asset_id, version, replaced_by, replaced_on FROM version WHERE asset_id='a-leave' AND replaced_by IS NOT NULL"),
 6: ("Expiring in the next 60 days, by owner",
     """SELECT a.owner_id, c.asset_id, c.expires FROM certification c JOIN asset a ON a.id=c.asset_id
        WHERE c.state IN ('Certified','Expiring') AND c.expires BETWEEN :today AND date(:today,'+60 days') ORDER BY a.owner_id"""),
 7: ("May G read A for P for U now; if not why and who can fix",
     """SELECT g.id AS agent, a.id AS asset, :purpose AS purpose,
        CASE WHEN g.state NOT IN ('Certified','Expiring') THEN 'AGENT_NOT_CERTIFIED'
             WHEN c.state NOT IN ('Certified','Expiring') THEN 'NOT_READABLE_STATE'
             WHEN p.purpose_id IS NULL OR ap.purpose_id IS NULL THEN 'PURPOSE_NOT_ALLOWED'
             ELSE 'ALLOW' END AS decision, a.owner_id AS who_can_fix
        FROM agent_card g, asset a, app_user u
        JOIN certification c ON c.asset_id=a.id AND c.version=(SELECT version FROM version v WHERE v.asset_id=a.id AND v.replaced_by IS NULL)
        LEFT JOIN policy p ON p.asset_id=a.id AND p.purpose_id=:purpose
        LEFT JOIN agent_purpose ap ON ap.agent_id=g.id AND ap.purpose_id=:purpose
        WHERE g.id='ag-hr' AND a.id='a-rev' AND u.id='u1'"""),
 8: ("Agents that read superseded/Blocked sources last month, and which answers",
     """SELECT d.agent_id, d.asset_id, d.version, d.answer_id FROM decision d
        JOIN certification c ON c.asset_id=d.asset_id AND c.version=d.version
        JOIN agent_card g ON g.id=d.agent_id
        WHERE d.outcome='ALLOW' AND c.state IN ('Superseded','Blocked') AND d.ts>=date(:today,'-60 days')"""),
 9: ("What a change to a definition touches",
     """SELECT 'asset' AS kind, a.id FROM asset a WHERE a.concept_id='net_revenue'
        UNION SELECT 'agent', d.agent_id FROM decision d JOIN asset a ON a.id=d.asset_id WHERE a.concept_id='net_revenue'
        UNION SELECT 'semantic', l.asset_id FROM semantic_asset_link l WHERE l.concept_id='net_revenue'"""),
 10: ("Agent's purposes, tier and own certification",
     "SELECT g.id, ap.purpose_id, g.autonomy_tier, g.state, g.expires FROM agent_card g JOIN agent_purpose ap ON ap.agent_id=g.id JOIN purpose p ON p.id=ap.purpose_id WHERE g.id='ag-fin'"),
 11: ("Actions an agent may take on an asset, preconditions, reversibility",
     """SELECT x.id, x.precondition, x.reversible, x.requires_tier, g.autonomy_tier FROM agent_action aa
        JOIN governed_action x ON x.id=aa.action_id JOIN agent_card g ON g.id=aa.agent_id
        JOIN asset a ON a.type=x.asset_type WHERE aa.agent_id='ag-hr' AND a.id='a-leave'"""),
 12: ("Who certified, who checked, did the blind check agree",
     """SELECT c.asset_id, c.version, o1.name AS certified_by, o2.name AS checked_by, c.blind_check_agreed FROM certification c
        JOIN owner o1 ON o1.id=c.certified_by JOIN owner o2 ON o2.id=c.checked_by WHERE c.asset_id='a-rev'"""),
 13: ("Share of agent reads existing policy would refuse (shadow + enforce)",
     """SELECT ROUND(1.0*SUM(CASE WHEN c.state NOT IN ('Certified','Expiring') OR p.purpose_id IS NULL THEN 1 ELSE 0 END)/COUNT(*),3) AS gap, COUNT(*) AS reads
        FROM decision d JOIN certification c ON c.asset_id=d.asset_id AND c.version=d.version
        LEFT JOIN policy p ON p.asset_id=d.asset_id AND p.purpose_id=d.purpose_id"""),
 14: ("Refusals in the last 30 days resolved, by whom, how fast",
     """SELECT d.id, d.primary_reason, o.name, julianday(d.resolved_on)-julianday(d.ts) AS days FROM decision d
        JOIN owner o ON o.id=d.resolved_by WHERE d.outcome='DENY' AND d.ts>=date(:today,'-30 days')"""),
 15: ("Prompts and eval sets encoding a concept, and are they Certified",
     """SELECT l.asset_id, a.type, l.concept_id, c.state FROM semantic_asset_link l JOIN asset a ON a.id=l.asset_id
        JOIN certification c ON c.asset_id=l.asset_id"""),
}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--json"); args = ap.parse_args()
    db = sqlite3.connect(":memory:")
    db.executescript((HERE / "schema.sql").read_text())
    db.executescript((HERE / "sample.sql").read_text())
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    used, out, ok = set(), [], True
    for n, (q, sql) in CQ.items():
        rows = db.execute(sql, {"today": TODAY, "purpose": "answer_question"}).fetchall()
        used |= {t for t in tables if re.search(rf"\b{t}\b", sql)}
        ok &= bool(rows)
        out.append({"cq": n, "question": q, "rows": rows})
        print(f"CQ{n:02} {'PASS' if rows else 'FAIL'}  {q}\n      {rows[:3]}")
    unused = sorted(tables - used)
    print(f"\n{sum(bool(o['rows']) for o in out)}/15 answered. Tables never needed: {unused or 'none'}")
    if args.json:
        Path(args.json).write_text(json.dumps({"results": out, "unused_tables": unused}, indent=2, default=str))
    raise SystemExit(0 if ok and not unused else 1)


if __name__ == "__main__":
    main()
