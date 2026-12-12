#!/usr/bin/env python3
"""LangGraph agent layer for the Hackathon Eligibility MCP tools.

The MCP server (server.py) exposes three deterministic tools. This module
wraps them in a real LangGraph StateGraph so an agent workflow can run the
full check as explicit, inspectable steps:

    extract_deadlines -> list_excluded_countries -> check_eligibility
        -> (verdict == "unverified") flag_missing_info -> summarize
        -> (otherwise) --------------------------------> summarize

The verdict itself still comes from the deterministic core in
eligibility.py — LangGraph orchestrates the steps and carries the state,
it does not guess. Missing information still produces "unverified".

Requires the optional dependency in requirements-langgraph.txt; the MCP
server and CLI remain zero-dependency.

Examples:
  .venv/bin/python langgraph_agent.py examples/amplify-your-ideas.txt
  .venv/bin/python langgraph_agent.py --demo
  .venv/bin/python langgraph_agent.py examples/agent-stack-48.txt --json
"""

from __future__ import annotations

import argparse
import json
import operator
import pathlib
import sys
from typing import Annotated, TypedDict

try:
    from langgraph.graph import END, START, StateGraph
except ImportError as exc:  # pragma: no cover - exercised only without the dep
    raise SystemExit(
        "langgraph_agent.py needs the optional LangGraph dependency.\n"
        "Install it with:  pip install -r requirements-langgraph.txt\n"
        "(The MCP server and cli.py do not need it.)"
    ) from exc

from eligibility import check_eligibility, extract_deadlines, list_excluded_countries

HERE = pathlib.Path(__file__).parent
DEFAULT_PROFILE = {"country_of_residence": "Vietnam", "age": 30, "is_student": False}

DEMO_CASES = [
    ("amplify-your-ideas.txt", "Amplify Your Ideas (AWS) — Vietnam excluded"),
    ("pico-space-program.txt", "Build with AI – PICO Space Program — limited country list"),
    ("agent-stack-48.txt", "Agent Stack 48 — global, eligible (this hackathon)"),
    ("relate-neo4j.txt", "Relate by Neo4j — eligible"),
    ("github-student-pack.txt", "GitHub Student Developer Pack — students only"),
    ("missing-info.txt", "Vague rules page — must return unverified"),
]


class AgentState(TypedDict, total=False):
    """State carried through the graph; each node fills in its own slice."""

    rules_text: str
    profile: dict
    source_url: str | None
    deadlines: dict            # output of extract_deadlines
    country_rules: dict        # output of list_excluded_countries
    verdict: dict              # output of check_eligibility
    next_steps: list[str]      # only when the verdict is unverified
    report: dict               # final structured result from summarize
    trace: Annotated[list[str], operator.add]  # node names, in run order


def node_extract_deadlines(state: AgentState) -> dict:
    return {
        "deadlines": extract_deadlines(state["rules_text"]),
        "trace": ["extract_deadlines"],
    }


def node_list_excluded_countries(state: AgentState) -> dict:
    return {
        "country_rules": list_excluded_countries(state["rules_text"]),
        "trace": ["list_excluded_countries"],
    }


def node_check_eligibility(state: AgentState) -> dict:
    return {
        "verdict": check_eligibility(
            state["rules_text"], state["profile"], state.get("source_url")),
        "trace": ["check_eligibility"],
    }


def route_after_check(state: AgentState) -> str:
    """Unverified verdicts get an explicit follow-up step, never a guess."""
    if state["verdict"]["verdict"] == "unverified":
        return "flag_missing_info"
    return "summarize"


def node_flag_missing_info(state: AgentState) -> dict:
    steps = [
        f"Find the missing piece before recommending this event: {item}"
        for item in state["verdict"]["missing_info"]
    ]
    steps.append("Fetch the official rules page and re-run check_eligibility "
                 "with the full eligibility section.")
    return {"next_steps": steps, "trace": ["flag_missing_info"]}


def node_summarize(state: AgentState) -> dict:
    verdict = state["verdict"]
    report = {
        "verdict": verdict["verdict"],
        "reasons": verdict["reasons"],
        "evidence": verdict["evidence"],
        "deadline_vn": verdict["deadline_vn"],
        "deadlines": state["deadlines"]["deadlines"],
        "excluded_countries": state["country_rules"]["excluded_countries"],
        "allowed_countries_only": state["country_rules"]["allowed_countries_only"],
        "is_global": state["country_rules"]["is_global"],
        "missing_info": verdict["missing_info"],
        "next_steps": state.get("next_steps", []),
        "profile": state["profile"],
        "disclaimer": verdict["disclaimer"],
    }
    return {"report": report, "trace": ["summarize"]}


def build_graph():
    """Compile the eligibility-check StateGraph."""
    graph = StateGraph(AgentState)
    graph.add_node("extract_deadlines", node_extract_deadlines)
    graph.add_node("list_excluded_countries", node_list_excluded_countries)
    graph.add_node("check_eligibility", node_check_eligibility)
    graph.add_node("flag_missing_info", node_flag_missing_info)
    graph.add_node("summarize", node_summarize)

    graph.add_edge(START, "extract_deadlines")
    graph.add_edge("extract_deadlines", "list_excluded_countries")
    graph.add_edge("list_excluded_countries", "check_eligibility")
    graph.add_conditional_edges(
        "check_eligibility",
        route_after_check,
        {"flag_missing_info": "flag_missing_info", "summarize": "summarize"},
    )
    graph.add_edge("flag_missing_info", "summarize")
    graph.add_edge("summarize", END)
    return graph.compile()


_GRAPH = None


def run_agent(rules_text: str, profile: dict, source_url: str | None = None) -> dict:
    """Run the graph end to end and return the structured report.

    The report carries the verdict, quoted evidence, deadlines (converted
    to Asia/Ho_Chi_Minh), excluded/allowed country lists, missing info,
    next steps for unverified verdicts, and the node trace.
    """
    global _GRAPH
    if _GRAPH is None:
        _GRAPH = build_graph()
    final_state = _GRAPH.invoke({
        "rules_text": rules_text,
        "profile": profile,
        "source_url": source_url,
        "trace": [],
    })
    report = dict(final_state["report"])
    report["graph_trace"] = final_state["trace"]
    return report


def _print_report(label: str, report: dict) -> None:
    print(f"\n=== {label}")
    print(f"    graph: {' -> '.join(report['graph_trace'])}")
    print(f"    verdict: {report['verdict']}   deadline_vn: {report['deadline_vn']}")
    for reason in report["reasons"]:
        print(f"    - {reason}")
    for missing in report["missing_info"]:
        print(f"    ? missing: {missing}")
    for step in report["next_steps"]:
        print(f"    -> {step}")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", nargs="?", help="Rules text file to check")
    parser.add_argument("--demo", action="store_true",
                        help="Run the graph over all bundled sample cases")
    parser.add_argument("--country", default="Vietnam")
    parser.add_argument("--age", type=int, default=30)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--student", dest="is_student", action="store_true", default=False)
    group.add_argument("--working", dest="is_student", action="store_false")
    parser.add_argument("--json", action="store_true", help="Print the full JSON report")
    args = parser.parse_args(argv)

    profile = {"country_of_residence": args.country, "age": args.age,
               "is_student": args.is_student}

    if args.demo:
        print("Profile:", json.dumps(profile))
        for filename, label in DEMO_CASES:
            text = (HERE / "examples" / filename).read_text(encoding="utf-8")
            _print_report(label, run_agent(text, profile))
        return 0

    if not args.file:
        parser.error("give a rules text file, or use --demo")
    text = pathlib.Path(args.file).read_text(encoding="utf-8")
    report = run_agent(text, profile)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        _print_report(args.file, report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
