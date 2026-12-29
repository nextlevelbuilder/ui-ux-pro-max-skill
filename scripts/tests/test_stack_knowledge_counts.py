"""The stack guide's catalog sentence must match the live runtime data.

Regression for #881: `stack/docs/STACK.md` still advertised 22 tech stacks
after PySide6/Qt brought the catalog to 23.
"""

import csv
import re
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
DATA = REPO / "src" / "ui-ux-pro-max" / "data"
STACK_DOC = REPO / "stack" / "docs" / "STACK.md"

CLAIM_RE = re.compile(
    r"(\d+) searchable UI styles,\s*"
    r"(\d+) color palettes,\s*"
    r"(\d+) font\s+pairings,\s*"
    r"(\d+) UX guidelines,\s*"
    r"(\d+) chart types,.*?"
    r"and (\d+) tech stacks",
    re.DOTALL,
)


def csv_row_count(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def searchable_style_count():
    with (DATA / "styles.csv").open(encoding="utf-8", newline="") as handle:
        return sum(
            1 for row in csv.DictReader(handle) if row["Status"] != "deprecated"
        )


class StackGuideCatalogClaimsTest(unittest.TestCase):
    def test_catalog_sentence_matches_live_data(self):
        text = STACK_DOC.read_text(encoding="utf-8")
        match = CLAIM_RE.search(text)
        self.assertIsNotNone(match, "catalog sentence not found in stack/docs/STACK.md")
        claimed = [int(value) for value in match.groups()]
        actual = [
            searchable_style_count(),
            csv_row_count("colors.csv"),
            csv_row_count("typography.csv"),
            csv_row_count("ux-guidelines.csv"),
            csv_row_count("charts.csv"),
            len(list((DATA / "stacks").glob("*.csv"))),
        ]
        self.assertEqual(
            claimed,
            actual,
            "stack/docs/STACK.md catalog counts are stale: "
            f"claimed {claimed}, data has {actual}",
        )


if __name__ == "__main__":
    unittest.main()
