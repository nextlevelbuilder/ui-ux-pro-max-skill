#!/usr/bin/env python3
"""Contracts and zero-JS isolation regression tests for the streamlit stack."""

import csv
import sys
import unittest
from pathlib import Path
from urllib.parse import urlsplit

SCRIPTS_DIR = Path(__file__).resolve().parents[1]
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from core import (DATA_DIR, STACK_CONFIG, STACK_CURRENT_APPLICABILITY,
                  search_stack)  # noqa: E402
from validate_data import STACK_OFFICIAL_HOSTS  # noqa: E402


def _streamlit_rows():
    path = DATA_DIR / STACK_CONFIG["streamlit"]["file"]
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class TestStreamlitStack(unittest.TestCase):
    def test_rows_have_explicit_freshness_and_official_docs(self):
        rows = _streamlit_rows()
        self.assertGreaterEqual(len(rows), 40)
        for row in rows:
            with self.subTest(row=row["No"]):
                self.assertEqual(row["Status"], "active")
                self.assertTrue(
                    row["Applies To"].startswith(
                        STACK_CURRENT_APPLICABILITY["streamlit"]
                    )
                )
                self.assertRegex(row["Verified At"], r"^\d{4}-\d{2}-\d{2}$")
                parsed = urlsplit(row["Docs URL"])
                self.assertEqual(parsed.scheme, "https")
                self.assertIn(parsed.hostname, STACK_OFFICIAL_HOSTS["streamlit"])

    def test_streamlit_structure_query_forbids_js_scaffolding(self):
        result = search_stack(
            "Streamlit app.py pages requirements.txt architecture",
            "streamlit",
            max_results=3,
        )
        self.assertGreater(result["count"], 0)
        top = result["results"][0]
        combined = " ".join(
            top[field] for field in ("Guideline", "Do", "Don't", "Code Good")
        )
        for token in ("app.py", "pages/", "requirements.txt"):
            self.assertIn(token, combined)
        for forbidden in (
            "package.json",
            "Node",
            "npm",
            "React",
            "Vue",
            "Angular",
            "Svelte",
            "TypeScript",
            "Vite",
            "Webpack",
        ):
            self.assertIn(forbidden, top["Don't"])

    def test_old_version_without_curated_legacy_rows_abstains(self):
        result = search_stack("Streamlit 1.28 caching", "streamlit")
        self.assertEqual(result["count"], 0)


if __name__ == "__main__":
    unittest.main()
