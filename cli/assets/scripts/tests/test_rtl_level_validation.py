#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""rtl_level is a controlled vocabulary used by --rtl filtering."""

import csv
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SCRIPTS_DIR.parent / "data"
sys.path.insert(0, str(SCRIPTS_DIR))

from core import RTL_LEVELS  # noqa: E402
from validate_data import _check_style_contract  # noqa: E402


def _rows(name):
    with (DATA_DIR / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


class RtlLevelValidationTests(unittest.TestCase):
    def setUp(self):
        self.styles = _rows("styles.csv")
        self.products = _rows("products.csv")
        self.reasoning = _rows("ui-reasoning.csv")

    def _problems(self, styles=None, products=None):
        problems = []
        _check_style_contract(
            styles if styles is not None else self.styles,
            products if products is not None else self.products,
            self.reasoning,
            problems,
        )
        return [p for p in problems if "rtl_level" in p]

    def test_current_catalogs_use_only_valid_rtl_levels(self):
        self.assertEqual(set(RTL_LEVELS), {"full", "partial", "caveats"})
        self.assertEqual(self._problems(), [])

    def test_invalid_style_rtl_level_is_reported(self):
        styles = [dict(row) for row in self.styles]
        styles[0]["rtl_level"] = "Full"
        problems = self._problems(styles=styles)
        self.assertEqual(len(problems), 1)
        self.assertIn(f"[style:{styles[0]['Style ID']}] invalid rtl_level 'Full'", problems)

    def test_missing_product_rtl_level_is_reported(self):
        products = [dict(row) for row in self.products]
        products[0]["rtl_level"] = ""
        problems = self._problems(products=products)
        self.assertEqual(len(problems), 1)
        self.assertIn(f"[product:{products[0]['Product Type']}] invalid rtl_level ''", problems)


if __name__ == "__main__":
    unittest.main()
