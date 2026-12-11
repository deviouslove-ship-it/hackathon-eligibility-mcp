#!/usr/bin/env python3
"""Hackathon Eligibility MCP server (stdio transport, JSON-RPC 2.0).

Implements the Model Context Protocol handshake (initialize / tools/list /
tools/call) directly on the standard library so it runs from a clean
checkout with zero dependencies:  python3 server.py

Tools:
  - check_eligibility(rules_text, profile, source_url?)
  - extract_deadlines(rules_text)
  - list_excluded_countries(rules_text)
"""

from __future__ import annotations

import json
import sys
import urllib.request

from eligibility import check_eligibility, extract_deadlines, list_excluded_countries

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "check_eligibility",
        "description": (
            "Check whether a person may enter a hackathon, based ONLY on the "
            "official rules text supplied. Returns a structured verdict "
            "(eligible | ineligible | unverified) with quoted evidence, the "
            "submission deadline converted to Asia/Ho_Chi_Minh time, and an "
            "explicit list of missing information instead of guessing."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "rules_text": {"type": "string",
                               "description": "Full text of the official rules/eligibility page."},
                "rules_url": {"type": "string",
                              "description": "Alternative: URL of the official rules page to fetch."},
                "profile": {
                    "type": "object",
                    "properties": {
                        "country_of_residence": {"type": "string", "example": "Vietnam"},
                        "age": {"type": "integer"},
                        "is_student": {"type": "boolean"},
                    },
                    "required": ["country_of_residence"],
                },
                "source_url": {"type": "string",
                               "description": "Citation URL attached to each evidence quote."},
            },
            "required": ["profile"],
        },
    },
    {
        "name": "extract_deadlines",
        "description": "Extract submission deadlines from rules text and convert them to Asia/Ho_Chi_Minh (UTC+7) time.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "rules_text": {"type": "string"},
                "rules_url": {"type": "string"},
            },
        },
    },
    {
        "name": "list_excluded_countries",
        "description": (
            "List countries the rules explicitly exclude, countries entry is "
            "limited to, and whether the event claims worldwide entry — each "
            "with quoted evidence."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "rules_text": {"type": "string"},
                "rules_url": {"type": "string"},
            },
        },
    },
]


def _rules_text(args: dict) -> str:
    if args.get("rules_text"):
        return args["rules_text"]
    url = args.get("rules_url")
    if url:
        req = urllib.request.Request(url, headers={"User-Agent": "hackathon-eligibility-mcp/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310 - caller-supplied official URL
            return resp.read().decode("utf-8", errors="replace")
    raise ValueError("Provide rules_text or rules_url.")


def call_tool(name: str, args: dict) -> dict:
    if name == "check_eligibility":
        return check_eligibility(_rules_text(args), args.get("profile") or {},
                                 args.get("source_url") or args.get("rules_url"))
    if name == "extract_deadlines":
        return extract_deadlines(_rules_text(args))
    if name == "list_excluded_countries":
        return list_excluded_countries(_rules_text(args))
    raise ValueError(f"Unknown tool: {name}")


def handle(message: dict) -> dict | None:
    method = message.get("method", "")
    msg_id = message.get("id")
    params = message.get("params") or {}

    def result(payload):
        return {"jsonrpc": "2.0", "id": msg_id, "result": payload}

    def error(code, text):
        return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": text}}

    if method == "initialize":
        return result({
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "hackathon-eligibility-mcp", "version": "1.0.0"},
        })
    if method in ("notifications/initialized", "notifications/cancelled"):
        return None
    if method == "ping":
        return result({})
    if method == "tools/list":
        return result({"tools": TOOLS})
    if method == "tools/call":
        try:
            payload = call_tool(params.get("name", ""), params.get("arguments") or {})
        except Exception as exc:  # surface as tool error, keep server alive
            return result({"content": [{"type": "text", "text": f"Error: {exc}"}],
                           "isError": True})
        return result({
            "content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}],
            "structuredContent": payload,
            "isError": False,
        })
    if msg_id is None:
        return None
    return error(-32601, f"Method not found: {method}")


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle(message)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
