#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for Traditional Chinese search aliases and Chinese-script
aware typography / preview locale.

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from core import search  # noqa: E402
from design_system import (  # noqa: E402
    DesignSystemGenerator,
    _chinese_script,
    _infer_chinese_lang,
    resolve_preview_locale,
)


class TestTraditionalChineseAliases(unittest.TestCase):
    def test_traditional_and_taiwan_terms_match_products(self):
        cases = {
            "儀表板": "Analytics Dashboard",
            "電商網站": "E-commerce",
            "醫療診所": "Healthcare App",
            "人工智慧": "AI/Chatbot Platform",
            "資安": "Cybersecurity Platform",
            "外送": "Restaurant/Food Service",
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                result = search(query, domain="product", max_results=3)
                self.assertGreater(result["count"], 0, f"expected hits for {query}")
                self.assertEqual(result["results"][0]["Product Type"], expected)

    def test_script_names_reach_chinese_font_pairings(self):
        hant = search("繁體中文網站", domain="typography", max_results=1)
        self.assertEqual(hant["results"][0]["Font Pairing Name"], "Chinese Traditional")
        hans = search("简体中文网站", domain="typography", max_results=1)
        self.assertEqual(hans["results"][0]["Font Pairing Name"], "Chinese Simplified")


class TestChineseScriptInference(unittest.TestCase):
    def test_infers_script_from_distinctive_characters(self):
        self.assertEqual(_infer_chinese_lang("醫療診所預約"), "zh-Hant")
        self.assertEqual(_infer_chinese_lang("医疗诊所预约"), "zh-Hans")
        self.assertEqual(_infer_chinese_lang("中文"), "zh")
        self.assertEqual(_infer_chinese_lang("简体中文和繁体中文网站"), "zh-Hans")

    def test_leaves_non_chinese_text_alone(self):
        for text in ("clinic", "ECサイト", "医療クリニック", "繁体中文のサイト", "클리닉", "عيادة", ""):
            with self.subTest(text=text):
                self.assertIsNone(_infer_chinese_lang(text))

    def test_maps_language_tags_to_scripts(self):
        for tag in ("zh-Hant", "zh-TW", "zh-HK", "zh-Hant-TW", "zh_TW"):
            self.assertEqual(_chinese_script(tag), "hant", tag)
        for tag in ("zh-Hans", "zh-CN", "zh-SG"):
            self.assertEqual(_chinese_script(tag), "hans", tag)
        for tag in ("zh", "en", "ja", None, ""):
            self.assertIsNone(_chinese_script(tag), tag)

    def test_preview_locale(self):
        self.assertEqual(resolve_preview_locale("醫療診所"), ("zh-Hant", "ltr"))
        self.assertEqual(resolve_preview_locale("医疗诊所"), ("zh-Hans", "ltr"))
        self.assertEqual(resolve_preview_locale("clinic"), ("en", "ltr"))
        self.assertEqual(resolve_preview_locale("عيادة")[1], "rtl")


class TestChineseTypographySelection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.generator = DesignSystemGenerator()

    def _fonts(self, query, **kwargs):
        ds = self.generator.generate(query, **kwargs)
        return ds["lang"], ds["typography"]["heading"], ds["typography"]["body"]

    def test_traditional_query_gets_tc_fonts(self):
        self.assertEqual(self._fonts("醫療診所預約系統"), ("zh-Hant", "Noto Serif TC", "Noto Sans TC"))

    def test_simplified_query_gets_sc_fonts(self):
        self.assertEqual(self._fonts("医疗诊所预约系统"), ("zh-Hans", "Noto Sans SC", "Noto Sans SC"))

    def test_named_script_can_differ_from_the_prompt_script(self):
        cases = {
            "设计一个繁体中文网站": ("zh-Hant", "Noto Serif TC", "Noto Sans TC"),
            "设计一个正體中文网站": ("zh-Hant", "Noto Serif TC", "Noto Sans TC"),
            "設計一個簡體中文網站": ("zh-Hans", "Noto Sans SC", "Noto Sans SC"),
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                self.assertEqual(self._fonts(query), expected)

    def test_script_name_does_not_select_traditional_finance(self):
        self.assertEqual(self.generator.generate("繁体中文网站")["category"], "General")
        self.assertEqual(self.generator.generate("繁體中文 SaaS")["category"], "SaaS (General)")

    def test_explicit_lang_overrides_script_name(self):
        self.assertEqual(self._fonts("繁體中文網站", lang="zh-CN"),
                         ("zh-CN", "Noto Sans SC", "Noto Sans SC"))

    def test_explicit_lang_selects_fonts_for_english_query(self):
        self.assertEqual(self._fonts("medical clinic booking", lang="zh-TW")[1:], ("Noto Serif TC", "Noto Sans TC"))
        self.assertEqual(self._fonts("medical clinic booking", lang="zh-CN")[1:], ("Noto Sans SC", "Noto Sans SC"))

    def test_explicit_script_overrides_region_for_font_selection(self):
        for tag in ("zh-Hans-TW", "zh-Hans-HK", "zh-Hans-MO"):
            with self.subTest(tag=tag):
                self.assertEqual(self._fonts("medical clinic booking", lang=tag),
                                 (tag, "Noto Sans SC", "Noto Sans SC"))
        self.assertEqual(self._fonts("medical clinic booking", lang="zh-Hant-CN"),
                         ("zh-Hant-CN", "Noto Serif TC", "Noto Sans TC"))

    def test_chinese_project_name_selects_fonts(self):
        self.assertEqual(self._fonts("medical clinic", project_name="仁心診所")[:2], ("zh-Hant", "Noto Serif TC"))

    def test_english_query_keeps_latin_pairing(self):
        lang, heading, _ = self._fonts("medical clinic booking")
        self.assertEqual(lang, "en")
        self.assertNotIn("TC", heading)
        self.assertNotIn("SC", heading)


if __name__ == "__main__":
    unittest.main(verbosity=2)
