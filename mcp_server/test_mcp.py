"""End-to-end test of the MCP binding through a real MCP client (in-process transport)."""
import asyncio, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "mcp_server"))
from mcp import Client  # noqa: E402
from server import build_server, demo_registry  # noqa: E402


def payload(res):
    if getattr(res, "structured_content", None) is not None:
        sc = res.structured_content
        return sc.get("result", sc) if isinstance(sc, dict) else sc
    return json.loads(res.content[0].text)


async def main():
    log = ROOT / "reports" / "mcp_decisions.jsonl"
    log.unlink(missing_ok=True)
    reg, content, claims, fixed = demo_registry()
    srv = build_server(reg, content, claims, "hr-assistant", log, lambda: fixed)
    checks = []
    async with Client(srv) as c:
        tools = sorted(t.name for t in (await c.list_tools()).tools)
        checks.append(("four tools exposed", tools == ["mfea_act", "mfea_explain", "mfea_find", "mfea_read"], tools))

        found = payload(await c.call_tool("mfea_find", {"concept": "leave_policy"}))
        checks.append(("find returns states, no content", all("content" not in f for f in found) and len(found) == 2, found))

        reads = payload(await c.call_tool("mfea_read", {"asset_ids": ["policy-leave-v7", "chunk-v6-12"], "purpose": "answer_policy_question"}))
        v7, chunk = reads
        checks.append(("certified asset: content + context packet", v7["outcome"] == "ALLOW" and "24 days" in v7["context_packet"]["content"], v7["outcome"]))
        checks.append(("superseded-source chunk: refused, no content", chunk["outcome"] == "DENY" and "context_packet" not in chunk, chunk["primary_reason"]))

        ex = payload(await c.call_tool("mfea_explain", {"decision_id": chunk["decision_id"]}))
        checks.append(("explain names reason and owner", ex["primary_reason"] == "NOT_READABLE_STATE" and ex["owner"] == "hr-owner", ex))

        old = payload(await c.call_tool("mfea_read", {"asset_ids": ["policy-leave-v6"], "purpose": "answer_policy_question"}))[0]
        checks.append(("superseded asset points to readable successor", old["successor"] == "policy-leave-v7", old["successor"]))

        mk = payload(await c.call_tool("mfea_read", {"asset_ids": ["policy-leave-v7"], "purpose": "marketing"}))[0]
        checks.append(("purpose outside policy refused", mk["primary_reason"] == "PURPOSE_NOT_ALLOWED", mk["primary_reason"]))

        act = payload(await c.call_tool("mfea_act", {"action_id": "apply_discount", "params": {"amount": 12, "idempotency_key": "k"}}))
        checks.append(("action above limit needs confirmation", act["verdict"] == "NEEDS_CONFIRMATION", act))

        # F-05 at the protocol level: an action re-checks the reads it rests on, just before effect.
        ok_act = payload(await c.call_tool("mfea_act", {"action_id": "create_ticket", "params": {"idempotency_key": "k-20"},
                                                        "based_on": [v7["decision_id"]]}))
        checks.append(("action on a current source allowed", ok_act["verdict"] == "ALLOW", ok_act))
        reg["assets"]["policy-leave-v7"]["state"] = "Superseded"; reg["epoch"] = 43   # retired after the read
        stale = payload(await c.call_tool("mfea_act", {"action_id": "create_ticket", "params": {"idempotency_key": "k-21"},
                                                       "based_on": [v7["decision_id"]]}))
        checks.append(("action on a source retired after the read refused", stale["verdict"] == "STALE_SOURCE", stale))

        # HC-09 at the protocol level: the tool schema has no identity argument to forge.
        schema = next(t for t in (await c.list_tools()).tools if t.name == "mfea_read").input_schema
        checks.append(("no identity/claims argument in tool schema", not ({"user", "claims", "role", "sub"} & set(schema.get("properties", {}))), list(schema.get("properties", {}))))

    lines = [json.loads(l) for l in log.read_text().splitlines()]
    checks.append(("every read and action logged", len(lines) == 7, len(lines)))
    ok = True
    for name, passed, detail in checks:
        ok &= passed
        print(f"{'PASS' if passed else 'FAIL'}  {name}  -> {detail if not passed else ''}")
    print(f"\n{sum(p for _, p, _ in checks)}/{len(checks)} MCP checks pass.")
    Path(ROOT / "reports" / "mcp_test.json").write_text(json.dumps([{"check": n, "pass": p} for n, p, _ in checks], indent=2))
    raise SystemExit(0 if ok else 1)


asyncio.run(main())
