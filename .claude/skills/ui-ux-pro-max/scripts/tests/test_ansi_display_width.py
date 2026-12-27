#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for display-column padding in design_system.py (issue #609 item #8).

`ansi_ljust("仪表盘", 10)` previously measured Unicode code points rather than
terminal display columns, producing 13 columns for double-width CJK characters
and misaligned ASCII box borders for multilingual titles or combining marks.

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from design_system import BOX_WIDTH, ansi_ljust, display_width, format_ascii_box  # noqa: E402


class TestAnsiDisplayWidth(unittest.TestCase):
    def test_ansi_ljust_pads_cjk_by_display_columns(self):
        padded = ansi_ljust("仪表盘", 10)
        self.assertEqual(padded, "仪表盘    ")
        self.assertEqual(display_width(padded), 10)

    def test_ansi_ljust_handles_combining_marks_and_zero_width_chars(self):
        combining = ansi_ljust("e\u0301", 5)
        self.assertEqual(combining, "e\u0301    ")
        self.assertEqual(display_width(combining), 5)

        zero_width = ansi_ljust("a\u200b\u200db", 5)
        self.assertEqual(zero_width, "a\u200b\u200db   ")
        self.assertEqual(display_width(zero_width), 5)

    def test_ansi_ljust_combines_ansi_escapes_cjk_and_combining_marks(self):
        sample = "\033[38;2;30;64;175m██\033[0m 仪表盘 e\u0301"
        padded = ansi_ljust(sample, 20)
        self.assertEqual(display_width(padded), 20)
        self.assertTrue(padded.startswith(sample))

    def test_ansi_ljust_does_not_truncate_when_already_at_or_above_width(self):
        wide = "分析仪表盘"
        self.assertEqual(ansi_ljust(wide, 10), wide)
        self.assertEqual(ansi_ljust(wide, 6), wide)

    def test_long_project_names_wrap_without_losing_text(self):
        for name in ("Analytics  dashboard for a global manufacturing company",
                     "数据分析仪表盘" * 8, "X" * 75 + "\033[31m" + "Y" * 10 + "\033[0m"):
            with self.subTest(name=name):
                box = format_ascii_box({"project_name": name})
                title = [line for line in box.splitlines() if line.startswith("║")]
                self.assertTrue(all(display_width(line) == BOX_WIDTH + 1 for line in title))
                self.assertIn(name, "".join(line.strip("║ ") for line in title))
                self.assertEqual(box.count("\033[31m"), name.count("\033[31m"))

    def test_format_ascii_box_keeps_uniform_border_width_for_cjk_and_combining_text(self):
        for project_name in ("分析仪表盘", "ECサイト", "Cafe\u0301 Dashboard"):
            with self.subTest(project_name=project_name):
                box = format_ascii_box({
                    "project_name": project_name,
                    "pattern": {
                        "name": "数据看板模式 Data Pattern",
                        "conversion": "核心转化路径 e\u0301",
                        "cta_placement": "顶部导航按钮",
                        "sections": "概览 Hero > 指标卡片 > 表格细节",
                    },
                    "style": {
                        "name": "极简设计",
                        "keywords": "简洁, 高对比度, e\u0301legant",
                        "best_for": "企业后台控制台与数据分析平台",
                    },
                    "colors": {
                        "primary": "#1E40AF",
                        "notes": "适合中文与日文界面的高对比度配色方案",
                    },
                    "typography": {
                        "heading": "Noto Sans SC",
                        "body": "Inter",
                        "mood": "清晰、现代、专业",
                    },
                })
                for idx, line in enumerate(box.splitlines(), 1):
                    self.assertEqual(
                        display_width(line),
                        BOX_WIDTH + 1,
                        f"line {idx} misaligned: {line!r}",
                    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
