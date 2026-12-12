# Hackathon Eligibility MCP

**An MCP server that tells an AI agent whether *you* are actually allowed to enter a hackathon — with quoted evidence, or an honest "unverified" instead of a guess.**

Built for **Agent Stack 48** (lablab.build), track **Tools & Toolkits for AI Agents**.

## The problem

Hackathon announcements shout about prize pools and say "open worldwide". The official rules often say something else, buried in an eligibility section: a list of excluded countries, a students-only clause, an age floor. In one week of scanning hackathons for a working developer in Vietnam (December 2026), two headline events turned out to exclude Vietnam in their official rules — **Amplify Your Ideas** (AWS Builder Center, $100k cash prize) lists Vietnam among excluded countries, and **Build with AI – PICO Space Program** (Devpost, $51k) limits entry to a list of US/Canada/European countries. An agent that recommends events from headlines alone will happily send you into a 48-hour build you were never eligible to submit.

## What it does

Three MCP tools. All of them work **only from the rules text you supply** (paste it, or pass `rules_url` to fetch the official page). Every conclusion carries the exact sentence it came from.

| Tool | Input | Output |
|---|---|---|
| `check_eligibility` | `rules_text` or `rules_url`, `profile` `{country_of_residence, age, is_student}`, optional `source_url` | Structured verdict (below) |
| `extract_deadlines` | `rules_text` or `rules_url` | Deadlines found, converted to **Asia/Ho_Chi_Minh (UTC+7)**, flagging any timezone the rules failed to state |
| `list_excluded_countries` | `rules_text` or `rules_url` | Excluded countries, allowed-only countries, worldwide-entry claim — each with quoted evidence |

### Verdict schema

```json
{
  "verdict": "eligible | ineligible | unverified",
  "reasons": ["Vietnam is named in the rules' excluded-country list."],
  "evidence": [{"kind": "excluded_countries", "quote": "The contest is not open to residents of the following countries: Cuba, Iran, North Korea, Syria, Russia, Belarus, Myanmar, Vietnam.", "source_url": "..."}],
  "deadline_vn": "2027-01-16T14:59:00+07:00",
  "missing_info": [],
  "disclaimer": "Verdict is based only on the rules text supplied to this tool..."
}
```

The key design rule: **missing information produces `unverified` plus a list of exactly what is missing — never a guessed `eligible`.** A vague announcement with no eligibility section returns `unverified`, so the agent knows to fetch the real rules page before recommending anything.

## Run it

Zero dependencies — Python 3.10+ standard library only.

```bash
# MCP server (stdio), for any MCP client
python3 server.py

# CLI demo over the bundled real cases
python3 cli.py demo

# Check one rules file for your own profile
python3 cli.py check examples/amplify-your-ideas.txt --country Vietnam --age 30 --working
python3 cli.py deadlines examples/agent-stack-48.txt
python3 cli.py excluded examples/amplify-your-ideas.txt

# Tests (unit + real MCP protocol integration)
python3 -m unittest discover -s tests -v
```

### Connect an MCP client

```json
{
  "mcpServers": {
    "hackathon-eligibility": {
      "command": "python3",
      "args": ["/absolute/path/to/hackathon-eligibility-mcp/server.py"]
    }
  }
}
```

Then an agent workflow looks like: *scan listings → fetch each official rules page → `check_eligibility` with the user's profile → only recommend `eligible` events, surface `unverified` ones with their missing pieces, and drop `ineligible` ones with the quoted reason.*

## LangGraph agent layer

`langgraph_agent.py` wraps the three tools in a real [LangGraph](https://github.com/langchain-ai/langgraph) `StateGraph`, so the full check runs as explicit, inspectable agent steps with typed state carried between nodes:

```
extract_deadlines -> list_excluded_countries -> check_eligibility
    -> (verdict == "unverified") flag_missing_info -> summarize
    -> (otherwise) --------------------------------> summarize
```

LangGraph orchestrates the steps; the verdict still comes from the deterministic core, so `unverified` stays `unverified` — the graph just routes it through a `flag_missing_info` node that turns each missing piece into a concrete next step instead of letting an agent paper over the gap.

This layer is the project's only dependency, and it is optional: the MCP server, CLI and core stay zero-dependency.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-langgraph.txt   # langgraph==1.3.2

# Run the graph over all six bundled real cases
.venv/bin/python langgraph_agent.py --demo

# One rules file, full structured JSON report
.venv/bin/python langgraph_agent.py examples/amplify-your-ideas.txt --json
```

Real output from `--demo` (profile: Vietnam, 30, working):

```
=== Amplify Your Ideas (AWS) — Vietnam excluded
    graph: extract_deadlines -> list_excluded_countries -> check_eligibility -> summarize
    verdict: ineligible   deadline_vn: 2027-01-16T14:59:00+07:00
    - Vietnam is named in the rules' excluded-country list.
    - Age requirement (>= 18) is met.

=== Vague rules page — must return unverified
    graph: extract_deadlines -> list_excluded_countries -> check_eligibility -> flag_missing_info -> summarize
    verdict: unverified   deadline_vn: None
    ? missing: country eligibility (rules text names neither excluded nor allowed countries, nor worldwide entry)
    ? missing: submission deadline (not found in supplied rules text)
    -> Fetch the official rules page and re-run check_eligibility with the full eligibility section.
```

Programmatic use: `from langgraph_agent import run_agent; report = run_agent(rules_text, profile)` returns the verdict, quoted evidence, deadlines, excluded/allowed country lists, missing info, next steps, and the node trace.

## Bundled test cases (real, from December 2026)

`examples/` contains sample excerpts paraphrasing official rules verified that week; `tests/` asserts the expected verdict for a Vietnamese working developer:

1. **Amplify Your Ideas (AWS)** → `ineligible` — Vietnam in the excluded-country list.
2. **Build with AI – PICO Space Program** → `ineligible` — Vietnam not in the allowed-country list.
3. **Agent Stack 48** (this hackathon) → `eligible`, deadline `2026-12-13T22:00:00+07:00`.
4. **Relate by Neo4j** → `eligible`, deadline converted to Vietnam time.
5. **GitHub Student Developer Pack** → `ineligible` — students only, profile is working.
6. **Vague announcement, no eligibility section** → `unverified` with missing pieces listed.

## Architecture

```
eligibility.py   Pure, deterministic core: country-rule extraction
                 (excluded / allowed-only / worldwide), student and age
                 requirements, deadline parsing + timezone conversion.
                 No network, no LLM, fully unit-testable.
server.py        MCP server over stdio (JSON-RPC 2.0: initialize,
                 tools/list, tools/call). Optional rules_url fetching.
cli.py           Human-friendly demo/CLI over the same core.
langgraph_agent.py
                 LangGraph StateGraph agent layer orchestrating the three
                 tools (optional dependency, requirements-langgraph.txt).
tests/           19 tests: real cases, edge cases, MCP protocol session,
                 LangGraph graph runs (skip cleanly without langgraph).
examples/        Sample rules excerpts used by the demo and tests.
assets/          Cover image, presentation, demo video.
demo.html        Static demo page (open locally or via GitHub Pages).
```

Why deterministic parsing instead of an LLM call? Eligibility is a compliance question: the same rules text must always produce the same verdict, and every verdict must point at the sentence that decided it. An agent can still use an LLM *around* this tool — to find rules pages, summarize, and explain — while the verdict itself stays auditable. The bundled LangGraph layer is exactly that orchestration, minus the guessing.

## Limitations (honest ones)

- Parses English rules text; country coverage is a curated list (~70 countries + aliases like "Viet Nam").
- Sentence-level heuristics: unusual phrasing can be missed, which is exactly why the fallback is `unverified`, not `eligible`.
- Deadlines without a stated timezone are flagged (`timezone_assumed_utc: true`) rather than silently trusted.
- Always confirm on the official rules page before investing build time — the tool says so in every response.

## Transparency

This project was built during the official Agent Stack 48 window (from 23:00 ICT, 11 Dec 2026) with AI assistance for coding, testing, and materials preparation, under the direction of the participant. Sample excerpts in `examples/` paraphrase official rules for testing and are labeled as such; they are not verbatim official text.
