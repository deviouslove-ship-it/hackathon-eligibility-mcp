"""Unit tests using real cases from a week of hackathon scanning (Dec 2026).

Expected verdicts were verified against the official rules pages on the
dates noted in each sample file. Profile: Vietnamese working developer, 30.
Run: python3 -m unittest discover -s tests -v
"""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))

from eligibility import check_eligibility, extract_deadlines, list_excluded_countries

EXAMPLES = pathlib.Path(__file__).parent.parent / "examples"
PROFILE = {"country_of_residence": "Vietnam", "age": 30, "is_student": False}


def load(name):
    return (EXAMPLES / name).read_text(encoding="utf-8")


class RealCasesTest(unittest.TestCase):
    def test_amplify_vietnam_excluded(self):
        result = check_eligibility(load("amplify-your-ideas.txt"), PROFILE)
        self.assertEqual(result["verdict"], "ineligible")
        self.assertTrue(any("Vietnam" in r for r in result["reasons"]))
        self.assertTrue(any("Vietnam" in e["quote"] for e in result["evidence"]))

    def test_pico_country_not_listed(self):
        result = check_eligibility(load("pico-space-program.txt"), PROFILE)
        self.assertEqual(result["verdict"], "ineligible")

    def test_agent_stack_48_eligible_with_vn_deadline(self):
        result = check_eligibility(load("agent-stack-48.txt"), PROFILE)
        self.assertEqual(result["verdict"], "eligible")
        self.assertEqual(result["deadline_vn"], "2026-12-13T22:00:00+07:00")
        self.assertEqual(result["missing_info"], [])

    def test_relate_eligible_deadline_converted(self):
        result = check_eligibility(load("relate-neo4j.txt"), PROFILE)
        self.assertEqual(result["verdict"], "eligible")
        self.assertEqual(result["deadline_vn"], "2026-12-12T09:00:00+07:00")

    def test_student_only_rejects_working_profile(self):
        result = check_eligibility(load("github-student-pack.txt"), PROFILE)
        self.assertEqual(result["verdict"], "ineligible")
        student = dict(PROFILE, is_student=True)
        self.assertNotEqual(
            check_eligibility(load("github-student-pack.txt"), student)["verdict"],
            "ineligible")

    def test_missing_info_is_unverified_not_a_guess(self):
        result = check_eligibility(load("missing-info.txt"), PROFILE)
        self.assertEqual(result["verdict"], "unverified")
        self.assertTrue(any("country" in m for m in result["missing_info"]))


class EdgeCasesTest(unittest.TestCase):
    def test_viet_nam_alias(self):
        text = ("The contest is not open to residents of Viet Nam, Cuba, or Iran. "
                "Submissions close December 20, 2026 at 12:00 PM UTC.")
        self.assertEqual(check_eligibility(text, PROFILE)["verdict"], "ineligible")

    def test_underage_rejected(self):
        text = load("agent-stack-48.txt")
        young = dict(PROFILE, age=16)
        self.assertEqual(check_eligibility(text, young)["verdict"], "ineligible")

    def test_missing_age_is_unverified(self):
        text = load("agent-stack-48.txt")
        no_age = {"country_of_residence": "Vietnam", "is_student": False}
        result = check_eligibility(text, no_age)
        self.assertEqual(result["verdict"], "unverified")
        self.assertTrue(any("age" in m for m in result["missing_info"]))

    def test_excluded_countries_listing(self):
        result = list_excluded_countries(load("amplify-your-ideas.txt"))
        self.assertIn("Vietnam", result["excluded_countries"])
        self.assertIn("Cuba", result["excluded_countries"])

    def test_allowed_only_listing(self):
        result = list_excluded_countries(load("pico-space-program.txt"))
        self.assertIn("United States", result["allowed_countries_only"])
        self.assertNotIn("Vietnam", result["allowed_countries_only"])

    def test_deadline_timezone_conversion_pt(self):
        result = extract_deadlines(load("amplify-your-ideas.txt"))
        self.assertEqual(len(result["deadlines"]), 1)
        # Jan 15, 2027 23:59 PT (UTC-8) == Jan 16, 2027 14:59 in Vietnam.
        self.assertEqual(result["deadlines"][0]["deadline_vn"],
                         "2027-01-16T14:59:00+07:00")

    def test_deadline_without_timezone_flagged(self):
        text = "Submissions are due December 20, 2026 at 11:59 PM."
        result = extract_deadlines(text)
        self.assertEqual(len(result["deadlines"]), 1)
        self.assertTrue(result["deadlines"][0]["timezone_assumed_utc"])

    def test_no_deadline_no_invention(self):
        result = extract_deadlines(load("missing-info.txt"))
        self.assertEqual(result["deadlines"], [])


if __name__ == "__main__":
    unittest.main()
