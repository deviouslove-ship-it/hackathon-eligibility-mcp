#!/usr/bin/env python3
"""Command-line demo for the Hackathon Eligibility MCP tools.

Examples:
  python3 cli.py check examples/amplify-your-ideas.txt --country Vietnam --age 30 --working
  python3 cli.py deadlines examples/agent-stack-48.txt
  python3 cli.py excluded examples/amplify-your-ideas.txt
  python3 cli.py demo          # run all bundled sample cases
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from eligibility import check_eligibility, extract_deadlines, list_excluded_countries

HERE = pathlib.Path(__file__).parent
DEFAULT_PROFILE = {"country_of_residence": "Vietnam", "age": 30, "is_student": False}

DEMO_CASES = [
    ("amplify-your-ideas.txt", "Amplify Your Ideas (AWS) — big prize, Vietnam excluded"),
    ("pico-space-program.txt", "Build with AI – PICO Space Program — limited country list"),
    ("agent-stack-48.txt", "Agent Stack 48 — global, eligible (this hackathon)"),
    ("relate-neo4j.txt", "Relate by Neo4j — eligible, deadline imminent"),
    ("github-student-pack.txt", "GitHub Student Developer Pack — students only"),
    ("missing-info.txt", "Vague rules page — must return unverified, not a guess"),
]


def _read(path: str) -> str:
    return pathlib.Path(path).read_text(encoding="utf-8")


def _print(payload: dict) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def demo() -> int:
    print("Profile:", json.dumps(DEFAULT_PROFILE))
    for filename, label in DEMO_CASES:
        text = _read(str(HERE / "examples" / filename))
        verdict = check_eligibility(text, DEFAULT_PROFILE)
        print(f"\n=== {label}")
        print(f"    verdict: {verdict['verdict']}   deadline_vn: {verdict['deadline_vn']}")
        for reason in verdict["reasons"]:
            print(f"    - {reason}")
        for missing in verdict["missing_info"]:
            print(f"    ? missing: {missing}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Check eligibility from a rules text file")
    p_check.add_argument("file")
    p_check.add_argument("--country", default="Vietnam")
    p_check.add_argument("--age", type=int, default=None)
    group = p_check.add_mutually_exclusive_group()
    group.add_argument("--student", dest="is_student", action="store_true", default=None)
    group.add_argument("--working", dest="is_student", action="store_false")

    for name in ("deadlines", "excluded"):
        p = sub.add_parser(name)
        p.add_argument("file")

    sub.add_parser("demo", help="Run all bundled sample cases")

    args = parser.parse_args(argv)
    if args.command == "demo":
        return demo()
    text = _read(args.file)
    if args.command == "check":
        profile = {"country_of_residence": args.country}
        if args.age is not None:
            profile["age"] = args.age
        if args.is_student is not None:
            profile["is_student"] = args.is_student
        _print(check_eligibility(text, profile))
    elif args.command == "deadlines":
        _print(extract_deadlines(text))
    elif args.command == "excluded":
        _print(list_excluded_countries(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
