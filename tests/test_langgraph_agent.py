"""Tests for the LangGraph agent layer (langgraph_agent.py).

These run the real compiled StateGraph over the bundled sample cases.
LangGraph is an optional dependency (requirements-langgraph.txt), so the
whole module skips cleanly when it is not installed — the zero-dependency
core suite must stay green on a plain Python install.

Run with the venv:  .venv/bin/python -m unittest discover -s tests -v
"""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

try:
    import langgraph  # noqa: F401
except ImportError:
    langgraph = None

EXAMPLES = pathlib.Path(__file__).parent.parent / "examples"
PROFILE = {"country_of_residence": "Vietnam", "age": 30, "is_student": False}


def load(name):
    return (EXAMPLES / name).read_text(encoding="utf-8")


@unittest.skipUnless(langgraph is not None,
                     "langgraph not installed (optional dependency)")
class LangGraphAgentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from langgraph_agent import run_agent
        cls.run_agent = staticmethod(run_agent)

    def test_vietnam_excluded_case(self):
        report = self.run_agent(load("amplify-your-ideas.txt"), PROFILE)
        self.assertEqual(report["verdict"], "ineligible")
        self.assertIn("Vietnam", report["excluded_countries"])
        self.assertTrue(any("Vietnam" in e["quote"] for e in report["evidence"]))
        self.assertEqual(report["deadline_vn"], "2027-01-16T14:59:00+07:00")
        self.assertEqual(report["next_steps"], [])
        self.assertEqual(
            report["graph_trace"],
            ["extract_deadlines", "list_excluded_countries",
             "check_eligibility", "summarize"])

    def test_eligible_case(self):
        report = self.run_agent(load("agent-stack-48.txt"), PROFILE)
        self.assertEqual(report["verdict"], "eligible")
        self.assertTrue(report["is_global"])
        self.assertEqual(report["deadline_vn"], "2026-12-13T22:00:00+07:00")
        self.assertEqual(report["missing_info"], [])
        self.assertNotIn("flag_missing_info", report["graph_trace"])

    def test_missing_info_routes_to_flag_node(self):
        report = self.run_agent(load("missing-info.txt"), PROFILE)
        self.assertEqual(report["verdict"], "unverified")
        self.assertTrue(report["missing_info"])
        self.assertTrue(report["next_steps"])
        self.assertEqual(
            report["graph_trace"],
            ["extract_deadlines", "list_excluded_countries",
             "check_eligibility", "flag_missing_info", "summarize"])

    def test_allowed_only_and_student_cases(self):
        pico = self.run_agent(load("pico-space-program.txt"), PROFILE)
        self.assertEqual(pico["verdict"], "ineligible")
        self.assertIn("United States", pico["allowed_countries_only"])

        student_pack = self.run_agent(load("github-student-pack.txt"), PROFILE)
        self.assertEqual(student_pack["verdict"], "ineligible")


if __name__ == "__main__":
    unittest.main()
