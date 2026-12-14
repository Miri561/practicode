"""End-to-end: spawn the real server over stdio and talk MCP to it, as a Host would."""
import json
import sys
from pathlib import Path

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


def _call(tmp_path, steps):
    params = StdioServerParameters(
        command=sys.executable, args=[str(ROOT / "main.py")],
        env={"KEYBOARD_FIXER_ALLOWED_DIRS": str(tmp_path),
             "KEYBOARD_FIXER_TERMS_FILE": str(tmp_path / "t.json")})

    async def run():
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as client:
                await client.initialize()
                return await steps(client)
    return anyio.run(run)


def _data(result):
    return json.loads(result.content[0].text)


def test_tools_are_discoverable_with_schemas_and_descriptions(tmp_path):
    async def steps(client):
        return await client.list_tools(), await client.list_prompts()
    tools, prompts = _call(tmp_path, steps)
    names = {t.name for t in tools.tools}
    assert {"scan_file", "scan_text", "convert_text", "apply_corrections",
            "undo_last_fix", "remember_term"} <= names
    scan = next(t for t in tools.tools if t.name == "scan_file")
    assert "Use when" in scan.description and scan.inputSchema["required"] == ["path"]
    assert [p.name for p in prompts.prompts] == ["fix_keyboard_layout"]


def test_full_fix_flow_over_the_wire_with_real_dictionary(tmp_path):
    f = tmp_path / "note.txt"
    f.write_text("קניתי את הבגד במידה דצשךך\nהוא אמר לי שלום עם\n", encoding="utf-8")

    async def steps(client):
        scan = _data(await client.call_tool("scan_file", {"path": str(f)}))
        by = {s["original"]: s for s in scan["data"]["suspects"]}
        s = by["דצשךך"]
        loc = s["location"]
        fix = {"segment_id": loc["segment_id"], "start": loc["start"], "end": loc["end"],
               "original": s["original"], "replacement": "SMALL"}
        dry = _data(await client.call_tool("apply_corrections", {"path": str(f), "corrections": [fix]}))
        real = _data(await client.call_tool("apply_corrections", {
            "path": str(f), "corrections": [fix], "dry_run": False, "file_hash": scan["data"]["file_hash"]}))
        bad = _data(await client.call_tool("scan_file", {"path": str(tmp_path / "missing.txt")}))
        return scan, dry, real, bad

    scan, dry, real, bad = _call(tmp_path, steps)
    assert scan["ok"] and "both_valid" in scan["data"]["by_classification"]   # עם / go
    assert dry["data"]["dry_run"] is True
    assert real["data"]["applied"] == 1
    assert f.read_text(encoding="utf-8").startswith("קניתי את הבגד במידה SMALL")
    assert bad["ok"] is False and bad["error"]["code"] == "FILE_NOT_FOUND" and bad["error"]["hint"]
