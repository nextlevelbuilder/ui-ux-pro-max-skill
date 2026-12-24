#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for density dial and internal/dashboard app-shell coherence
in design_system.py (issue #613).

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -p "test_design_system_density.py" -v
"""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from design_system import (  # noqa: E402
    DesignSystemGenerator,
    format_ascii_box,
    format_markdown,
)


class TestDensityAndAppShellCoherence(unittest.TestCase):
    def setUp(self):
        self.generator = DesignSystemGenerator()

    def test_logistics_operations_admin_dashboard_density_8_avoids_landing_and_glassmorphism(self):
        result = self.generator.generate(
            "logistics operations admin dashboard",
            density=8,
        )

        pattern_name = result["pattern"]["name"].lower()
        sections = result["pattern"]["sections"].lower()
        style_name = result["style"]["name"].lower()
        effects = result["key_effects"].lower()

        self.assertNotIn("landing", pattern_name)
        self.assertIn("app shell", pattern_name)
        self.assertNotIn("hero", sections)
        self.assertNotIn("cta", sections)
        self.assertIn("table", sections)
        self.assertIn("filter", sections)
        self.assertNotIn("glassmorphism", style_name)
        self.assertNotIn("backdrop blur", effects)
        self.assertEqual(result["dials"]["density"], 8)
        self.assertEqual(result["dial_conflicts"], [])

    def test_internal_tool_queries_without_density_flag_get_app_shell_and_non_blur_style(self):
        for query in (
            "internal ERP back-office operations panel",
            "freight dispatch admin console",
            "B2B CRM operations dashboard",
        ):
            with self.subTest(query=query):
                result = self.generator.generate(query)
                self.assertIn("app shell", result["pattern"]["name"].lower())
                self.assertNotIn("hero", result["pattern"]["sections"].lower())
                self.assertNotIn("glassmorphism", result["style"]["name"].lower())
                self.assertNotIn("backdrop blur", result["key_effects"].lower())

    def test_high_density_dial_constrains_style_and_pattern(self):
        result = self.generator.generate("inventory tracker", density=8)
        self.assertIn("app shell", result["pattern"]["name"].lower())
        self.assertNotIn("hero", result["pattern"]["sections"].lower())
        self.assertNotIn("glassmorphism", result["style"]["name"].lower())
        self.assertNotIn("backdrop blur", result["key_effects"].lower())

    def test_standard_density_7_matches_its_label_and_keeps_curated_pattern(self):
        """Density 7 is labelled Standard, so it must not trigger the Dense tier (#697)."""
        result = self.generator.generate("inventory tracker", density=7)

        self.assertEqual(result["dials"]["density"], 7)
        self.assertEqual(result["dials"]["density_label"], "Standard")
        self.assertNotIn("app shell", result["pattern"]["name"].lower())

        dense = self.generator.generate("inventory tracker", density=8)
        self.assertEqual(dense["dials"]["density_label"], "Dense / Dashboard")
        self.assertIn("app shell", dense["pattern"]["name"].lower())

    def test_marketing_landing_query_without_high_density_keeps_landing_pattern(self):
        result = self.generator.generate("SaaS product marketing landing page")
        self.assertNotIn("app shell", result["pattern"]["name"].lower())

    def test_customer_facing_dashboards_without_density_dial_preserve_curated_patterns(self):
        for query in (
            "SaaS dashboard for a B2B cloud product",
            "accessible healthcare analytics dashboard for patients",
            "fintech banking app with a secure dark dashboard",
        ):
            with self.subTest(query=query):
                result = self.generator.generate(query)
                self.assertNotIn("app shell", result["pattern"]["name"].lower())

    def test_remaining_density_style_conflict_is_reported_in_output(self):
        glass_only = {
            "Style ID": "glassmorphism",
            "Style Category": "Glassmorphism",
            "Type": "General",
            "Keywords": "Frosted glass, transparent, blurred background",
            "Effects & Animation": "Backdrop blur (10-20px)",
            "Best For": "Modern SaaS",
            "Light Mode ✓": "✓ Full",
            "Dark Mode ✓": "✓ Full",
        }
        with patch.object(
            DesignSystemGenerator,
            "_select_best_match",
            return_value=glass_only,
        ):
            result = self.generator.generate(
                "logistics operations admin dashboard",
                density=8,
            )

        self.assertTrue(result["dial_conflicts"])
        ascii_output = format_ascii_box(result)
        md_output = format_markdown(result)
        self.assertIn("Dial Note", ascii_output)
        self.assertIn("Density", ascii_output)
        self.assertIn("Dial Note", md_output)


if __name__ == "__main__":
    unittest.main()
