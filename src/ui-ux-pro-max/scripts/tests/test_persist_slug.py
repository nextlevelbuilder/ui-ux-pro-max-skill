#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for project/page slugs used by persist_design_system.

Non-ASCII project names (e.g. Chinese or Japanese) used to collapse to the
"default" slug, so two different projects shared design-system/default/.

Run with:
    python -m unittest discover -s scripts/tests -v
"""

import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from design_system import MAX_SLUG_LENGTH, DesignSystemGenerator, persist_design_system, safe_slug  # noqa: E402


class TestPersistSlug(unittest.TestCase):
    def test_non_ascii_projects_get_separate_folders(self):
        gen = DesignSystemGenerator()
        with tempfile.TemporaryDirectory() as out:
            first = persist_design_system(gen.generate("saas dashboard", "电商平台"), output_dir=out)
            second = persist_design_system(gen.generate("fintech app", "銀行アプリ"), output_dir=out)
            self.assertEqual(second["status"], "success")
            self.assertNotEqual(first["design_system_dir"], second["design_system_dir"])

    def test_ascii_names_slug_as_before(self):
        self.assertEqual(safe_slug("My App!"), "my-app")
        self.assertEqual(safe_slug("E-Commerce_v2"), "e-commerce_v2")
        self.assertEqual(safe_slug("!!!"), "default")

    def test_combining_marks_keep_names_distinct(self):
        self.assertEqual(safe_slug("हिन्दी"), "हिन्दी")
        self.assertNotEqual(safe_slug("कि"), safe_slug("की"))

    def test_long_non_ascii_names_persist(self):
        with tempfile.TemporaryDirectory() as out:
            result = persist_design_system(
                DesignSystemGenerator().generate("saas dashboard", "电商平台" * 40), page="結帳頁面" * 40, output_dir=out
            )
            self.assertEqual(result["status"], "success")
        first, second = safe_slug("电商" * 100 + "一"), safe_slug("电商" * 100 + "二")
        self.assertLessEqual(len(first.encode("utf-8")), MAX_SLUG_LENGTH)
        self.assertNotEqual(first, second)

    def test_slug_stays_a_single_safe_segment(self):
        for name in ("../../etc", "a/b\\c", "..", "电商/../平台"):
            slug = safe_slug(name)
            self.assertNotIn("/", slug)
            self.assertNotIn("\\", slug)
            self.assertNotIn(".", slug)
            self.assertTrue(slug)


if __name__ == "__main__":
    unittest.main()
