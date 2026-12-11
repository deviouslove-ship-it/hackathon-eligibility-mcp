"""Integration test: speak real MCP (JSON-RPC over stdio) to server.py."""

import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).parent.parent


class McpProtocolTest(unittest.TestCase):
    def run_session(self, messages):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "server.py")],
            input="\n".join(json.dumps(m) for m in messages) + "\n",
            capture_output=True, text=True, timeout=30, cwd=ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]

    def test_initialize_list_and_call(self):
        rules = (ROOT / "examples" / "amplify-your-ideas.txt").read_text(encoding="utf-8")
        responses = self.run_session([
            {"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "test", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
             "params": {"name": "check_eligibility",
                        "arguments": {"rules_text": rules,
                                      "profile": {"country_of_residence": "Vietnam",
                                                  "age": 30, "is_student": False}}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call",
             "params": {"name": "extract_deadlines", "arguments": {"rules_text": rules}}},
            {"jsonrpc": "2.0", "id": 5, "method": "tools/call",
             "params": {"name": "list_excluded_countries", "arguments": {"rules_text": rules}}},
        ])
        by_id = {r["id"]: r for r in responses}
        self.assertEqual(by_id[1]["result"]["serverInfo"]["name"],
                         "hackathon-eligibility-mcp")
        tool_names = [t["name"] for t in by_id[2]["result"]["tools"]]
        self.assertEqual(tool_names, ["check_eligibility", "extract_deadlines",
                                      "list_excluded_countries"])
        verdict = by_id[3]["result"]["structuredContent"]
        self.assertEqual(verdict["verdict"], "ineligible")
        self.assertEqual(len(by_id[4]["result"]["structuredContent"]["deadlines"]), 1)
        self.assertIn("Vietnam",
                      by_id[5]["result"]["structuredContent"]["excluded_countries"])


if __name__ == "__main__":
    unittest.main()
