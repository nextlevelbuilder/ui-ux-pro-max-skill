#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for Chinese and Japanese product search aliases (issue #609 item #7).

Verifies that common Chinese and Japanese product queries resolve accurately
even without whitespace word boundaries around CJK terms, while preserving
ASCII token boundaries and abstaining on unrelated CJK queries.

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from core import BM25, _normalize, detect_domain, search  # noqa: E402


class TestCjkProductSearchAliases(unittest.TestCase):
    def test_exact_cjk_product_queries_from_issue_609(self):
        ecommerce_zh = search("电商", domain="product", max_results=3)
        self.assertGreater(ecommerce_zh["count"], 0)
        self.assertEqual(ecommerce_zh["results"][0]["Product Type"], "E-commerce")

        ecommerce_ja = search("ECサイト", domain="product", max_results=3)
        self.assertGreater(ecommerce_ja["count"], 0)
        self.assertEqual(ecommerce_ja["results"][0]["Product Type"], "E-commerce")

        analytics_zh = search("分析仪表盘", domain="product", max_results=3)
        self.assertGreater(analytics_zh["count"], 0)
        self.assertEqual(analytics_zh["results"][0]["Product Type"], "Analytics Dashboard")

    def test_compound_cjk_queries_without_spaces_match_products(self):
        for query in ("电商网站", "アパレルECサイト", "在线教育平台", "医療クリニック", "分析ダッシュボード"):
            with self.subTest(query=query):
                result = search(query, domain="product", max_results=3)
                self.assertGreater(result["count"], 0, f"expected hits for {query}")

    def test_power_supplier_compounds_do_not_match_ecommerce(self):
        for query in ("供电商停电", "供電商停電", "供电商网站", "供電商網站"):
            with self.subTest(query=query):
                self.assertNotIn("ecommerce", _normalize(query))
                self.assertEqual(search(query, domain="product")["count"], 0)

    def test_ecommerce_alias_still_matches_valid_chinese_compounds(self):
        for query in ("电商网站", "電商網站", "跨境电商", "跨境電商",
                      "网购", "家電網購平台", "购物网站", "購物網站", "官網購物車",
                      "提供电商服务", "提供電商服務"):
            with self.subTest(query=query):
                result = search(query, domain="product")
                self.assertGreater(result["count"], 0)
                self.assertEqual(result["results"][0]["Product Type"], "E-commerce")

    def test_shopping_alias_does_not_cross_word_boundaries(self):
        for query in ("银行官网购汇", "銀行官網購匯", "国家电网购电记录"):
            with self.subTest(query=query):
                self.assertNotIn("ecommerce", _normalize(query))

    def test_auto_domain_routing_handles_cjk_product_queries(self):
        self.assertEqual(detect_domain("电商"), "product")
        self.assertEqual(detect_domain("ECサイト"), "product")

    def test_ascii_boundary_guard_and_unrelated_cjk_abstention(self):
        self.assertNotIn("ecommerce", _normalize("specサイト".lower()))
        self.assertEqual(search("天气预报", domain="product", max_results=3)["count"], 0)

        # Existing English boundary behavior stays intact
        tokens = BM25().tokenize("nav navigation navbar")
        self.assertIn("navigation", tokens)
        self.assertIn("navbar", tokens)
        self.assertNotIn("navigationigation", tokens)
        self.assertNotIn("navigationbar", tokens)


if __name__ == "__main__":
    unittest.main(verbosity=2)
