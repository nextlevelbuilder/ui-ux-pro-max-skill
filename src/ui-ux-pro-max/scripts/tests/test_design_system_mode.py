#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for color-mode coherence in design_system.py (issue #428).

Style, palette and anti-patterns used to be resolved independently, so a
dark-primary style could be returned alongside a light palette and a
"Dark mode by default" anti-pattern.

Stdlib-only (unittest, not pytest) to match test_core.py -- this project ships
with zero external dependencies.

Run with:
    python -m unittest discover -s scripts/tests -v
or directly:
    python scripts/tests/test_design_system_mode.py
"""

import ast
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from design_system import (  # noqa: E402
    _filter_anti_patterns_for_mode,
    _contrast_ratio,
    _light_mode_search_query,
    _mode_support_labels,
    _palette_is_dark,
    _query_wants_dark,
    _relative_luminance,
    _resolve_color_mode,
    _select_palette_for_mode,
    _style_is_dark_primary,
    BOX_WIDTH,
    DesignSystemGenerator,
    format_ascii_box,
    format_markdown,
    format_master_md,
    hex_to_ansi,
)  # noqa: I001 - private helpers first, public class last

LIGHT_PALETTE = {"Product Type": "SaaS", "Background": "#F8FAFC", "Foreground": "#020617"}
DARK_PALETTE = {"Product Type": "Fintech/Crypto", "Background": "#0F172A", "Foreground": "#F8FAFC"}

# Verbatim from styles.csv row "Modern Dark (Cinema Mobile)".
DARK_PRIMARY_STYLE = {
    "Style Category": "Modern Dark (Cinema Mobile)",
    "Light Mode ✓": "✓ Light mode only as exception",
    "Dark Mode ✓": "✓ Dark Mode Primary",
}
DUAL_MODE_STYLE = {
    "Style Category": "Minimalism",
    "Light Mode ✓": "✓ Full",
    "Dark Mode ✓": "✓ Full",
}


class TestLuminance(unittest.TestCase):
    def test_parses_six_and_three_digit_hex(self):
        self.assertAlmostEqual(_relative_luminance("#FFFFFF"), 1.0, places=6)
        self.assertAlmostEqual(_relative_luminance("#000000"), 0.0, places=6)
        self.assertAlmostEqual(_relative_luminance("#FFF"), 1.0, places=6)

    def test_returns_none_for_unparseable(self):
        for value in ("", "nope", "#12", "#GGGGGG", None):
            self.assertIsNone(_relative_luminance(value))

    def test_classifies_backgrounds_from_the_shipped_data(self):
        # Lightest dark background and darkest light background in colors.csv.
        self.assertTrue(_palette_is_dark({"Background": "#1F2937"}))
        self.assertFalse(_palette_is_dark({"Background": "#E8ECF1"}))

    def test_missing_background_is_not_dark(self):
        self.assertFalse(_palette_is_dark({}))
        self.assertFalse(_palette_is_dark(None))


class TestModeResolution(unittest.TestCase):
    def test_dark_primary_style_detected(self):
        self.assertTrue(_style_is_dark_primary(DARK_PRIMARY_STYLE))

    def test_dual_mode_style_is_not_dark_primary(self):
        self.assertFalse(_style_is_dark_primary(DUAL_MODE_STYLE))
        self.assertFalse(_style_is_dark_primary({}))

    def test_query_keywords(self):
        self.assertTrue(_query_wants_dark("fintech B2B professional dark mode"))
        self.assertTrue(_query_wants_dark("gaming app OLED"))
        self.assertFalse(_query_wants_dark("healthcare clinic booking app"))
        self.assertFalse(_query_wants_dark(""))

    def test_query_keywords_match_at_word_starts(self):
        self.assertFalse(_query_wants_dark("homeschooled learning app for kids"))
        self.assertFalse(_query_wants_dark("water-cooled gaming PC builder"))
        self.assertFalse(_query_wants_dark("pooled savings app"))
        self.assertTrue(_query_wants_dark("OLED-friendly gaming app"))
        self.assertTrue(_query_wants_dark("AMOLED black banking dashboard"))
        self.assertTrue(_query_wants_dark("saas with dark themes"))

    def test_negated_dark_request_is_not_a_dark_request(self):
        self.assertFalse(_query_wants_dark("banking app without dark mode"))
        self.assertFalse(_query_wants_dark("e-commerce store, avoid dark mode"))
        self.assertFalse(_query_wants_dark("banking app, no dark theme"))
        self.assertFalse(_query_wants_dark("crypto app avoid using dark theme"))
        self.assertTrue(_query_wants_dark("dark mode, not light mode"))

    def test_either_signal_resolves_dark(self):
        self.assertEqual(_resolve_color_mode("saas dark mode", DUAL_MODE_STYLE), "dark")
        self.assertEqual(_resolve_color_mode("saas", DARK_PRIMARY_STYLE), "dark")
        self.assertEqual(_resolve_color_mode("saas", DUAL_MODE_STYLE), "light")


class TestPaletteSelection(unittest.TestCase):
    def test_dark_mode_skips_light_palettes(self):
        chosen = _select_palette_for_mode([LIGHT_PALETTE, DARK_PALETTE], "dark")
        self.assertEqual(chosen["Background"], "#0F172A")

    def test_dark_mode_falls_back_to_top_hit_when_no_dark_ramp_exists(self):
        chosen = _select_palette_for_mode([LIGHT_PALETTE], "dark")
        self.assertEqual(chosen["Background"], "#F8FAFC")

    def test_light_mode_keeps_the_existing_top_hit_behaviour(self):
        chosen = _select_palette_for_mode([DARK_PALETTE, LIGHT_PALETTE], "light")
        self.assertEqual(chosen["Background"], "#0F172A")

    def test_empty_results(self):
        self.assertEqual(_select_palette_for_mode([], "dark"), {})

    def test_category_identity_wins_over_unrelated_dark_palette(self):
        chosen = _select_palette_for_mode(
            [LIGHT_PALETTE, DARK_PALETTE], "dark", "SaaS")
        self.assertEqual("SaaS", chosen["Product Type"])
        self.assertEqual("derived-dark", chosen["_mode_derivation"])
        self.assertTrue(_palette_is_dark(chosen))
        self.assertGreaterEqual(
            _contrast_ratio(chosen["Ring"], chosen["Background"]), 3.0)


class TestAntiPatternGating(unittest.TestCase):
    def test_dark_clause_dropped_others_kept(self):
        result = _filter_anti_patterns_for_mode(
            "Excessive animation + Dark mode by default", "dark")
        self.assertEqual(result, "Excessive animation")

    def test_light_mode_is_a_no_op(self):
        original = "Excessive animation + Dark mode by default"
        self.assertEqual(_filter_anti_patterns_for_mode(original, "light"), original)

    def test_unrelated_anti_patterns_survive_dark_mode(self):
        original = "Complex jargon + Tiny tap targets"
        self.assertEqual(_filter_anti_patterns_for_mode(original, "dark"), original)

    def test_empty_input(self):
        self.assertEqual(_filter_anti_patterns_for_mode("", "dark"), "")


class TestEndToEndCoherence(unittest.TestCase):
    """Check color-mode coherence for real design-system queries."""

    QUERY = "SaaS invoicing fintech B2B professional dark mode"

    def test_dark_query_gets_a_dark_background(self):
        ds = DesignSystemGenerator().generate(self.QUERY)
        background = ds["colors"]["background"]
        self.assertTrue(
            _palette_is_dark({"Background": background}),
            "dark-mode query returned a light background: {}".format(background),
        )

    def test_generator_exports_every_semantic_foreground_pair(self):
        colors = DesignSystemGenerator().generate("SaaS dashboard")["colors"]
        pairs = (
            ("on_primary", "primary"),
            ("on_secondary", "secondary"),
            ("on_accent", "accent"),
            ("foreground", "background"),
            ("card_foreground", "card"),
            ("muted_foreground", "muted"),
            ("on_destructive", "destructive"),
        )
        for foreground, background in pairs:
            with self.subTest(pair=foreground):
                self.assertTrue(colors[foreground])
                self.assertTrue(colors[background])
                self.assertGreaterEqual(
                    _contrast_ratio(colors[foreground], colors[background]), 4.5
                )
        self.assertEqual(colors["on_cta"], colors["on_accent"])

    def test_dark_query_foreground_is_lighter_than_background(self):
        ds = DesignSystemGenerator().generate(self.QUERY)
        background = _relative_luminance(ds["colors"]["background"])
        foreground = _relative_luminance(ds["colors"]["foreground"])
        self.assertIsNotNone(background)
        self.assertIsNotNone(foreground)
        self.assertGreater(foreground, background)

    def test_dark_query_does_not_advise_against_dark_mode(self):
        ds = DesignSystemGenerator().generate(self.QUERY)
        self.assertNotIn("dark mode", ds["anti_patterns"].lower())

    def test_light_query_keeps_a_light_background(self):
        ds = DesignSystemGenerator().generate("healthcare clinic booking app")
        self.assertFalse(_palette_is_dark({"Background": ds["colors"]["background"]}))

    def test_explicit_light_mode_keeps_the_product_query(self):
        generator = DesignSystemGenerator()
        default = generator.generate("operations dashboard")
        light = generator.generate("light mode operations dashboard")
        self.assertEqual(light["category"], default["category"])
        self.assertEqual(light["color_mode"], "light")
        self.assertNotEqual(light["style"]["light_mode"], "not-recommended")
        self.assertFalse(_palette_is_dark({"Background": light["colors"]["background"]}))

    def test_theme_and_page_words_do_not_change_the_product(self):
        generator = DesignSystemGenerator()
        for product, query in (
            ("saas dashboard", "saas dashboard dark mode"),
            ("analytics dashboard", "analytics dashboard dark mode"),
            ("telemedicine platform", "dark mode telemedicine platform"),
            ("dentist app", "dentist app dark mode"),
            ("restaurant platform", "dark mode restaurant platform"),
            ("bakery", "bakery landing page dark mode"),
            ("hotel", "Create a landing page with dark mode for a hotel"),
            ("hotel", "hotel landing page"),
            ("personal portfolio", "personal portfolio landing page"),
            ("telemedicine platform", "telemedicine platform web page"),
        ):
            with self.subTest(query=query):
                self.assertEqual(generator.generate(query)["category"],
                                 generator.generate(product)["category"])

    def test_page_words_do_not_change_fonts_and_colors(self):
        generator = DesignSystemGenerator()
        for page, site in (
            ("dentist landing page", "dentist website"),
            ("podcast landing page", "podcast website"),
            ("landing page in hebrew", "website in hebrew"),
            ("arabic landing page", "arabic website"),
        ):
            with self.subTest(query=page):
                landing, website = generator.generate(page), generator.generate(site)
                self.assertEqual(landing["typography"], website["typography"])
                self.assertEqual(landing["colors"], website["colors"])
        self.assertEqual(generator.generate("landing page in hebrew")["source_identities"]["typography"],
                         "Hebrew Modern")

    def test_products_the_request_names_still_match(self):
        generator = DesignSystemGenerator()
        for query, category in (
            ("music app dark mode", "Music Streaming"),
            ("budget app dark mode", "Personal Finance Tracker"),
            ("stock trading app dark mode", "Financial Dashboard"),
            ("notes website with dark mode", "Notes & Writing App"),
            ("Design a modern fitness app with dark mode and clean typography", "Fitness/Gym App"),
            ("conference landing page", "Conference / Symposium Landing Page"),
            ("linktree landing page", "Link-in-Bio Page Builder"),
            ("smart home page", "Smart Home/IoT Dashboard"),
        ):
            with self.subTest(query=query):
                self.assertEqual(generator.generate(query)["category"], category)

    def test_dark_mode_without_a_known_product_gets_a_dark_palette(self):
        generator = DesignSystemGenerator()
        for query in ("pizzeria website dark mode", "midnight pizzeria"):
            with self.subTest(query=query):
                ds = generator.generate(query)
                self.assertEqual(ds["category"], "General")
                self.assertEqual(ds["color_mode"], "dark")
                self.assertTrue(_palette_is_dark({"Background": ds["colors"]["background"]}))

    def test_explicit_light_theme_overrides_a_dark_product_default(self):
        generator = DesignSystemGenerator()
        default = generator.generate("developer tool")
        light = generator.generate("developer tool with a light-theme")
        self.assertEqual(default["color_mode"], "dark")
        self.assertEqual(light["color_mode"], "light")
        self.assertEqual(light["source_identities"]["color"], default["source_identities"]["color"])
        self.assertEqual(light["colors"]["primary"], default["colors"]["primary"])
        self.assertNotEqual(light["style"]["light_mode"], "not-recommended")
        self.assertFalse(_palette_is_dark({"Background": light["colors"]["background"]}))
        self.assertGreaterEqual(_contrast_ratio(light["colors"]["foreground"], light["colors"]["background"]), 4.5)
        self.assertNotIn("light mode default", light["anti_patterns"].lower())

    def test_explicit_light_mode_overrides_dark_hints(self):
        generator = DesignSystemGenerator()
        for query in ("OLED developer tool in light mode",
                      "developer tool with light mode, without dark mode"):
            with self.subTest(query=query):
                self.assertEqual(generator.generate(query)["color_mode"], "light")

    def test_negated_and_mixed_modes_keep_existing_dark_resolution(self):
        generator = DesignSystemGenerator()
        for query in ("developer tool without light mode", "developer tool with light and dark themes",
                      "developer tool with light mode and dark mode"):
            with self.subTest(query=query):
                self.assertEqual(generator.generate(query)["color_mode"], "dark")

    def test_negated_dark_mode_keeps_the_light_product_result(self):
        generator = DesignSystemGenerator()
        for product, query in (("banking app", "banking app without dark mode"),
                               ("e-commerce store", "e-commerce store, avoid dark mode")):
            with self.subTest(query=query):
                default = generator.generate(product)
                negated = generator.generate(query)
                self.assertEqual(negated["category"], default["category"])
                self.assertEqual(negated["color_mode"], "light")
                self.assertFalse(_palette_is_dark({"Background": negated["colors"]["background"]}))


class TestLightResultOutputCoherence(unittest.TestCase):
    """A light result that avoids dark mode must not also call dark "supported"."""

    QUERY = "beauty spa wellness"

    @classmethod
    def setUpClass(cls):
        cls.ds = DesignSystemGenerator().generate(cls.QUERY, "Serenity Spa")

    def test_dark_support_is_qualified_when_the_product_avoids_dark_mode(self):
        self.assertIn("dark mode", self.ds["anti_patterns"].lower())
        light, dark = _mode_support_labels(self.ds["style"], self.ds["anti_patterns"])
        self.assertIn("avoid for this product", dark)
        self.assertIn("avoid for this product", format_ascii_box(self.ds))
        self.assertIn("avoid for this product", format_markdown(self.ds))

    def test_labels_unchanged_when_dark_mode_is_not_avoided(self):
        style = {"light_mode": "supported", "dark_mode": "supported"}
        self.assertEqual(_mode_support_labels(style, "Harsh animations"),
                         ("supported", "supported"))

    def test_ascii_box_lines_never_overflow_the_border(self):
        for query in (self.QUERY, "SaaS invoicing fintech B2B professional dark mode"):
            with self.subTest(query=query):
                ds = DesignSystemGenerator().generate(query, motion=7)
                widths = {len(re.sub(r"\033\[[0-9;]*m", "", line))
                          for line in format_ascii_box(ds).splitlines()}
                self.assertEqual(widths, {BOX_WIDTH + 1})

    def test_master_button_text_meets_contrast_on_its_background(self):
        colors = self.ds["colors"]
        master = format_master_md(self.ds)
        primary = re.search(r"\.btn-primary \{\n  background: (#\w+);\n  color: (#\w+);", master)
        secondary = re.search(r"\.btn-secondary \{\n  background: transparent;\n  color: (#\w+);", master)
        self.assertGreaterEqual(_contrast_ratio(primary.group(2), primary.group(1)), 4.5)
        self.assertGreaterEqual(_contrast_ratio(secondary.group(1), colors["background"]), 4.5)


class TestHexToAnsi(unittest.TestCase):
    def test_unparseable_color_returns_empty_without_raising(self):
        with patch.dict(os.environ, {"COLORTERM": "truecolor"}):
            for value in ("#GGGGGG", "#12G4FF", "#FFFFFG", "#ZZZZZZ"):
                with self.subTest(value=value):
                    self.assertEqual(hex_to_ansi(value), "")

    def test_valid_color_still_renders_swatch(self):
        with patch.dict(os.environ, {"COLORTERM": "truecolor"}):
            self.assertIn("\u2588\u2588", hex_to_ansi("#FFFFFF"))


class TestPython39Compatibility(unittest.TestCase):
    """Shipped runtime scripts must import cleanly on Python 3.9 (#639 follow-up)."""

    def test_light_mode_search_query_helper(self):
        self.assertEqual(_light_mode_search_query("OLED tool light mode"), "OLED tool")
        self.assertIsNone(_light_mode_search_query("saas dashboard"))
        self.assertIsNone(_light_mode_search_query("tool with light mode and dark mode"))

    def test_runtime_scripts_avoid_unguarded_pep604_union_annotations(self):
        for script_path in sorted(SCRIPTS_DIR.glob("*.py")):
            source = script_path.read_text(encoding="utf-8")
            if "from __future__ import annotations" in source:
                continue
            tree = ast.parse(source, filename=str(script_path))
            for node in ast.walk(tree):
                annotations = []
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = node.args.posonlyargs + node.args.args + node.args.kwonlyargs
                    annotations.extend(arg.annotation for arg in args if arg.annotation)
                    if node.args.vararg and node.args.vararg.annotation:
                        annotations.append(node.args.vararg.annotation)
                    if node.args.kwarg and node.args.kwarg.annotation:
                        annotations.append(node.args.kwarg.annotation)
                    if node.returns:
                        annotations.append(node.returns)
                elif isinstance(node, ast.AnnAssign):
                    annotations.append(node.annotation)
                for annotation in annotations:
                    for sub in ast.walk(annotation):
                        if isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.BitOr):
                            self.fail(
                                f"{script_path.name}:{sub.lineno} uses PEP 604 `|` annotation without `from __future__ import annotations`"
                            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
