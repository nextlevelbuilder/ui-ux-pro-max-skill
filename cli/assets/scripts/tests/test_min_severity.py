"""--min-severity keeps only the rules that matter most."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS_DIR))

from core import (  # noqa: E402
    AVAILABLE_STACKS, CSV_CONFIG, DATA_DIR, SEVERITY_LEVELS, STACK_CONFIG, _load_csv,
    search, search_stack,
)

SEVERITY_DOMAINS = [name for name, config in CSV_CONFIG.items()
                    if "Severity" in config["output_cols"]]


def titles(result):
    return [row.get("Issue") or row.get("Guideline") for row in result["results"]]


class TestMinSeverity(unittest.TestCase):
    def test_filter_runs_before_the_result_limit(self):
        # The best three rules for this query are not all high, so a filter that
        # ran after the limit would return fewer than three.
        plain = search_stack("images", "nextjs", 3)
        self.assertIn("Medium", {row["Severity"] for row in plain["results"]})

        serious = search_stack("images", "nextjs", 3, min_severity="high")

        self.assertEqual(3, serious["count"])
        self.assertEqual({"High"}, {row["Severity"] for row in serious["results"]})

    def test_order_of_the_remaining_rules_does_not_change(self):
        everything = search("animation", "ux", 20)
        expected = [row["Issue"] for row in everything["results"]
                    if row["Severity"] in ("High", "Critical")]
        serious = titles(search("animation", "ux", 20, min_severity="high"))
        self.assertEqual(expected, serious[:len(expected)])

    def test_mixed_severity_counts_as_its_lower_part(self):
        def severities(level):
            rows = search("cache storage", "react", 20, min_severity=level)["results"]
            return {row["Severity"] for row in rows}

        self.assertIn("Low-Medium", severities("low"))
        self.assertEqual({"Medium", "Medium-High", "High"}, severities("medium"))
        self.assertEqual({"High"}, severities("high"))

    def test_an_exact_identifier_still_respects_the_minimum(self):
        # An identifier skips the ranking, so it needs its own check.
        self.assertEqual(
            ["Medium"], [row["Severity"] for row in search_stack("useReducer", "react")["results"]])
        serious = search_stack("useReducer", "react", 20, min_severity="high")
        self.assertNotIn("Medium", {row["Severity"] for row in serious["results"]})

    def test_every_severity_in_the_data_is_known(self):
        files = [CSV_CONFIG[name]["file"] for name in SEVERITY_DOMAINS]
        files += [STACK_CONFIG[stack]["file"] for stack in AVAILABLE_STACKS]
        for file in files:
            for row in _load_csv(DATA_DIR / file):
                with self.subTest(file=file, severity=row["Severity"]):
                    for part in row["Severity"].casefold().split("-"):
                        self.assertIn(part, SEVERITY_LEVELS)

    def test_rejects_domains_without_a_severity_and_unknown_levels(self):
        for domain in ("color", None):
            with self.subTest(domain=domain), self.assertRaisesRegex(ValueError, "ux"):
                search("form", domain, min_severity="high")
        with self.assertRaisesRegex(ValueError, "critical"):
            search_stack("form", "react", min_severity="urgent")


class TestMinSeverityCli(unittest.TestCase):
    def run_search(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "search.py"), *args],
            capture_output=True, text=True, encoding="utf-8")

    def test_flag_filters_json_results(self):
        completed = self.run_search(
            "images", "--stack", "nextjs", "--min-severity", "high", "--json")
        self.assertEqual(0, completed.returncode, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual("high", payload["min_severity"])
        self.assertEqual({"High"}, {row["Severity"] for row in payload["results"]})

    def test_says_when_only_weaker_rules_match(self):
        weaker = self.run_search(
            "cursor pointer", "--stack", "html-tailwind", "--min-severity", "critical")
        self.assertIn("none has severity critical", weaker.stdout)
        nothing = self.run_search(
            "zzqx", "--stack", "html-tailwind", "--min-severity", "critical")
        self.assertIn("did not hit the database", nothing.stdout)

    def test_rejects_other_modes(self):
        for args in (("--design-system",), ("--domain", "color"), ()):
            with self.subTest(args=args):
                completed = self.run_search("saas", *args, "--min-severity", "high")
                self.assertNotEqual(0, completed.returncode)
                self.assertIn("--min-severity", completed.stderr)


if __name__ == "__main__":
    unittest.main()
