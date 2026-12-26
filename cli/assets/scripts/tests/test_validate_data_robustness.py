#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regression tests for malformed 'No' values in validate_data.py.

validate_data.validate() promises to report every problem in one run instead
of failing fast. A non-numeric or blank 'No' cell previously escaped the CSV
gate and crashed validate() with ValueError/TypeError inside provenance checks.
"""

import csv
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import validate_data  # noqa: E402


def read_rows(name):
    with (validate_data.DATA_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_rows(path, rows, fieldnames):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


class TestRowNumber(unittest.TestCase):
    def test_accepts_positive_integers(self):
        self.assertEqual(validate_data._row_number({"No": "1"}), 1)
        self.assertEqual(validate_data._row_number({"No": " 42 "}), 42)

    def test_rejects_malformed_values(self):
        for row in ({"No": "abc"}, {"No": ""}, {"No": "0"}, {"No": "-3"},
                    {"No": "²"}, {"No": None}, {}):
            with self.subTest(row=row):
                self.assertIsNone(validate_data._row_number(row))


class TestInvalidNoColumn(unittest.TestCase):
    def test_check_file_reports_invalid_no_values(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_text("No,Name\n1,Alpha\nabc,Beta\n0,Gamma\n,Delta\n", encoding="utf-8")
            problems = []
            validate_data._check_file("domain:sample", path, ["Name"], ["Name"], problems)
        self.assertEqual(
            problems,
            [
                "[domain:sample] sample.csv: invalid 'No' value 'abc' on row 3 (expected a positive integer)",
                "[domain:sample] sample.csv: invalid 'No' value '0' on row 4 (expected a positive integer)",
                "[domain:sample] sample.csv: invalid 'No' value '' on row 5 (expected a positive integer)",
            ],
        )

    def test_duplicate_no_values_still_reported(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.csv"
            path.write_text("No,Name\n1,Alpha\n1,Beta\n01,Gamma\n", encoding="utf-8")
            problems = []
            validate_data._check_file("domain:sample", path, ["Name"], ["Name"], problems)
        self.assertEqual(
            problems,
            [
                "[domain:sample] sample.csv: duplicate 'No' value '1' on rows 2 and 3",
                "[domain:sample] sample.csv: duplicate 'No' value '1' on rows 2 and 4",
            ],
        )


class TestProvenanceWithMalformedNumbers(unittest.TestCase):
    def test_check_provenance_ignores_rows_without_a_valid_no(self):
        reasoning = read_rows("ui-reasoning.csv")
        styles = read_rows("styles.csv")
        reasoning[-1]["No"] = "abc"
        styles[-1]["No"] = ""
        problems = []
        validate_data._check_provenance(reasoning, styles, problems)
        self.assertEqual(problems, [])

    def test_validate_reports_malformed_no_values_instead_of_crashing(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "data"
            shutil.copytree(validate_data.DATA_DIR, root)
            reasoning_path = root / "ui-reasoning.csv"
            with reasoning_path.open(encoding="utf-8", newline="") as handle:
                reasoning = list(csv.DictReader(handle))
            fieldnames = list(reasoning[0].keys())
            reasoning[-1]["No"] = "abc"
            write_rows(reasoning_path, reasoning, fieldnames)
            with patch.object(validate_data, "DATA_DIR", root):
                problems = validate_data.validate()
        invalid = [problem for problem in problems if "invalid 'No' value" in problem]
        self.assertTrue(
            any("ui-reasoning.csv" in problem and "'abc'" in problem for problem in invalid),
            problems,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
