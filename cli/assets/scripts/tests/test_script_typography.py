#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for the font pairing of Arabic, Hebrew, Japanese, Korean and
Thai design systems. Chinese is covered by test_chinese_script_locale.py.

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import csv
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from core import DATA_DIR  # noqa: E402
from design_system import DesignSystemGenerator, resolve_preview_locale  # noqa: E402


class TestScriptTypography(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.generator = DesignSystemGenerator()
        with open(DATA_DIR / "google-fonts.csv", encoding="utf-8", newline="") as handle:
            cls.subsets = {row["Family"]: row["Subsets"].split(" | ") for row in csv.DictReader(handle)}

    def _assert_fonts_have(self, subset, typography):
        for role in ("heading", "body"):
            self.assertIn(subset, self.subsets[typography[role]], f"{role}: {typography[role]}")

    def test_request_language_selects_fonts_with_its_letters(self):
        cases = (
            ("متجر ملابس إلكتروني", "ar", "arabic"),
            ("אתר חדשות", "he", "hebrew"),
            ("レストランの予約サイト", "ja", "japanese"),
            ("온라인 쇼핑몰", "ko", "korean"),
            ("ร้านค้าออนไลน์", "th", "thai"),
        )
        for query, lang, subset in cases:
            with self.subTest(query=query):
                result = self.generator.generate(query)
                self.assertEqual(result["lang"], lang)
                self._assert_fonts_have(subset, result["typography"])

    def test_explicit_lang_selects_fonts_for_english_query(self):
        cases = {
            "arabic": ("ar", "AR_eg", "fa", "ps", "ur"),
            "hebrew": ("he", "yi"),
            "japanese": ("ja", "ja-JP"),
            "korean": ("ko",),
            "thai": ("th",),
        }
        for subset, tags in cases.items():
            for tag in tags:
                with self.subTest(tag=tag):
                    self._assert_fonts_have(subset, self.generator.generate("clinic", lang=tag)["typography"])

    def test_project_name_selects_fonts(self):
        result = self.generator.generate("beauty shop", project_name="서울 뷰티")
        self.assertEqual(result["lang"], "ko")
        self._assert_fonts_have("korean", result["typography"])

    def test_symbols_of_a_script_do_not_select_its_language(self):
        for query in ("price list in ฿ for hotel", "Café・Bar menu page"):
            with self.subTest(query=query):
                self.assertEqual(resolve_preview_locale(query), ("en", "ltr"))

    def test_rtl_letter_decides_in_mixed_text(self):
        self.assertEqual(resolve_preview_locale("レストラン مطعم"), ("ar", "rtl"))

    def test_other_languages_keep_the_ranked_pairing(self):
        ranked = self.generator.generate("clinic")["typography"]
        for tag in ("en", "de", "vi", "zh"):
            with self.subTest(tag=tag):
                self.assertEqual(self.generator.generate("clinic", lang=tag)["typography"], ranked)


if __name__ == "__main__":
    unittest.main(verbosity=2)
