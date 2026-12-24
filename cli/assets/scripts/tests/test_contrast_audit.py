#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for WCAG 2.1 contrast audit and --contrast-audit CLI wiring.

Stdlib-only (unittest, not pytest) to match test_core.py.

Run with:
    python -m unittest discover -s scripts/tests -v
or directly:
    python scripts/tests/test_contrast_audit.py
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from contrast_audit import (  # noqa: E402
    AA_LARGE,
    AA_NORMAL,
    audit_design_system_contrast,
    format_contrast_audit_ascii,
    format_contrast_audit_markdown,
    hex_to_hsl,
    hsl_to_hex,
    suggest_accessible_foreground,
    wcag_level,
)
from design_system import (  # noqa: E402
    _contrast_ratio,
    _palette_is_dark,
    generate_design_system,
)

SEARCH = SCRIPTS_DIR / "search.py"

LIGHT_COLORS = {
    "primary": "#3B82F6",
    "secondary": "#93C5FD",
    "accent": "#F97316",
    "cta": "#F97316",
    "on_accent": "#000000",
    "on_cta": "#000000",
    "background": "#FFFFFF",
    "foreground": "#0F172A",
    "text": "#0F172A",
    "border": "#E2E8F0",
}

DARK_COLORS = {
    "primary": "#1E3A8A",
    "secondary": "#1E40AF",
    "accent": "#9A3412",
    "cta": "#9A3412",
    "on_accent": "#FFFFFF",
    "on_cta": "#FFFFFF",
    "background": "#0F172A",
    "foreground": "#F8FAFC",
    "text": "#F8FAFC",
    "border": "#334155",
}

# Generator mismatch: some product palettes are dark while color_mode stays "light".
FINTECH_LIKE_COLORS = {
    "primary": "#2563EB",
    "secondary": "#3B82F6",
    "accent": "#F59E0B",
    "cta": "#F59E0B",
    "on_accent": "#000000",
    "on_cta": "#000000",
    "background": "#0F172A",
    "foreground": "#F8FAFC",
    "text": "#F8FAFC",
    "border": "#334155",
}


def _gray(level):
    return "#{:02X}{:02X}{:02X}".format(level, level, level)


def _backgrounds_by_mode(audit, pair="Text on Background"):
    return {
        row["mode"]: row["background"]
        for row in audit["pairs"]
        if row["pair"] == pair
    }


def _hue_degrees(hex_color):
    hsl = hex_to_hsl(hex_color)
    if hsl is None:
        return None
    return hsl[0] * 360.0


def _hue_delta(first, second):
    delta = abs(_hue_degrees(first) - _hue_degrees(second)) % 360.0
    return min(delta, 360.0 - delta)


def _run_search(*args):
    return subprocess.run(
        [sys.executable, str(SEARCH), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


class TestKnownWcagRatios(unittest.TestCase):
    def test_black_on_white_is_21(self):
        self.assertEqual(_contrast_ratio("#000000", "#FFFFFF"), 21.0)
        self.assertEqual(_contrast_ratio("#FFFFFF", "#000000"), 21.0)
        self.assertEqual(_contrast_ratio("#000", "#FFF"), 21.0)

    def test_identical_colors_are_1(self):
        self.assertEqual(_contrast_ratio("#000000", "#000000"), 1.0)
        self.assertEqual(_contrast_ratio("#FFFFFF", "#FFFFFF"), 1.0)
        self.assertEqual(_contrast_ratio("#3B82F6", "#3B82F6"), 1.0)

    def test_aa_normal_boundary_straddles_4_5(self):
        last_pass = first_fail = None
        for level in range(256):
            ratio = _contrast_ratio(_gray(level), "#FFFFFF")
            if ratio >= AA_NORMAL:
                last_pass = (level, ratio)
            elif last_pass is not None:
                first_fail = (level, ratio)
                break
        self.assertIsNotNone(last_pass)
        self.assertIsNotNone(first_fail)
        self.assertGreaterEqual(last_pass[1], AA_NORMAL)
        self.assertLess(first_fail[1], AA_NORMAL)
        self.assertEqual(first_fail[0], last_pass[0] + 1)
        self.assertIn(wcag_level(last_pass[1]), ("AA", "AAA"))
        self.assertIn(wcag_level(first_fail[1]), ("AA Large", "Fail"))

        passing = audit_design_system_contrast({
            "color_mode": "light",
            "colors": {
                "text": _gray(last_pass[0]),
                "foreground": _gray(last_pass[0]),
                "background": "#FFFFFF",
            },
            "dark_colors": {"background": "#FFFFFF", "text": _gray(last_pass[0]), "foreground": _gray(last_pass[0])},
        })
        text_pair = next(
            row for row in passing["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "light"
        )
        self.assertTrue(text_pair["wcag_aa"])
        self.assertGreaterEqual(text_pair["ratio"], AA_NORMAL)

        failing = audit_design_system_contrast({
            "color_mode": "light",
            "colors": {
                "text": _gray(first_fail[0]),
                "foreground": _gray(first_fail[0]),
                "background": "#FFFFFF",
            },
            "dark_colors": {"background": "#FFFFFF", "text": _gray(first_fail[0]), "foreground": _gray(first_fail[0])},
        })
        fail_pair = next(
            row for row in failing["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "light"
        )
        self.assertFalse(fail_pair["wcag_aa"])
        self.assertLess(fail_pair["ratio"], AA_NORMAL)

    def test_ui_large_text_boundary_straddles_3_0(self):
        last_pass = first_fail = None
        for level in range(256):
            ratio = _contrast_ratio(_gray(level), "#FFFFFF")
            if ratio >= AA_LARGE:
                last_pass = (level, ratio)
            elif last_pass is not None:
                first_fail = (level, ratio)
                break
        self.assertIsNotNone(last_pass)
        self.assertIsNotNone(first_fail)
        self.assertGreaterEqual(last_pass[1], AA_LARGE)
        self.assertLess(first_fail[1], AA_LARGE)
        self.assertEqual(wcag_level(first_fail[1]), "Fail")
        self.assertNotEqual(wcag_level(last_pass[1]), "Fail")

        passing = audit_design_system_contrast({
            "color_mode": "light",
            "colors": {
                "primary": _gray(last_pass[0]),
                "background": "#FFFFFF",
            },
            "dark_colors": {
                "primary": _gray(last_pass[0]),
                "background": "#FFFFFF",
            },
        })
        ui_pair = next(
            row for row in passing["pairs"]
            if row["pair"] == "Primary vs Background" and row["mode"] == "light"
        )
        self.assertEqual(ui_pair["target_ratio"], AA_LARGE)
        self.assertTrue(ui_pair["wcag_aa"])

        failing = audit_design_system_contrast({
            "color_mode": "light",
            "colors": {
                "primary": _gray(first_fail[0]),
                "background": "#FFFFFF",
            },
            "dark_colors": {
                "primary": _gray(first_fail[0]),
                "background": "#FFFFFF",
            },
        })
        fail_pair = next(
            row for row in failing["pairs"]
            if row["pair"] == "Primary vs Background" and row["mode"] == "light"
        )
        self.assertFalse(fail_pair["wcag_aa"])
        self.assertLess(
            _contrast_ratio(fail_pair["foreground"], fail_pair["background"]),
            AA_LARGE,
        )


class TestAccessibleSuggestion(unittest.TestCase):
    def test_failing_pair_suggestion_meets_target_and_preserves_hue(self):
        foreground = "#3B82F6"
        background = "#FFFFFF"
        self.assertLess(_contrast_ratio(foreground, background), AA_NORMAL)
        suggested, suggested_ratio = suggest_accessible_foreground(
            foreground, background, AA_NORMAL
        )
        self.assertIsNotNone(suggested)
        actual = _contrast_ratio(suggested, background)
        self.assertGreaterEqual(actual, AA_NORMAL)
        self.assertGreaterEqual(suggested_ratio, AA_NORMAL)
        self.assertAlmostEqual(suggested_ratio, round(actual, 2), places=2)
        self.assertLess(_hue_delta(foreground, suggested), 1.0)
        original_sat = hex_to_hsl(foreground)[1]
        suggested_sat = hex_to_hsl(suggested)[1]
        self.assertGreaterEqual(suggested_sat, original_sat - 1e-6)

    def test_suggestion_is_deterministic(self):
        first = suggest_accessible_foreground("#93C5FD", "#FFFFFF", AA_NORMAL)
        second = suggest_accessible_foreground("#93C5FD", "#FFFFFF", AA_NORMAL)
        self.assertEqual(first, second)

    def test_dark_background_lightens_foreground(self):
        foreground = "#1E3A8A"
        background = "#0F172A"
        self.assertLess(_contrast_ratio(foreground, background), AA_NORMAL)
        suggested, suggested_ratio = suggest_accessible_foreground(
            foreground, background, AA_NORMAL
        )
        self.assertGreaterEqual(suggested_ratio, AA_NORMAL)
        self.assertGreaterEqual(_contrast_ratio(suggested, background), AA_NORMAL)
        self.assertGreater(hex_to_hsl(suggested)[2], hex_to_hsl(foreground)[2])
        self.assertLess(_hue_delta(foreground, suggested), 1.0)

    def test_passing_pair_returns_original(self):
        hex_val, ratio = suggest_accessible_foreground("#000000", "#FFFFFF", AA_NORMAL)
        self.assertEqual(hex_val, "#000000")
        self.assertEqual(ratio, 21.0)

    def test_hsl_round_trip_keeps_hue_for_chromatic_colors(self):
        original = "#2563EB"
        hue, saturation, lightness = hex_to_hsl(original)
        restored = hsl_to_hex(hue, saturation, lightness)
        self.assertLess(_hue_delta(original, restored), 1.0)
        self.assertLess(abs(hex_to_hsl(restored)[1] - saturation), 0.02)
        self.assertLess(abs(hex_to_hsl(restored)[2] - lightness), 0.02)


class TestLightAndDarkPalettes(unittest.TestCase):
    def test_native_light_and_derived_dark_are_both_audited(self):
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": LIGHT_COLORS,
        })
        modes = {row["mode"] for row in audit["pairs"]}
        self.assertEqual(modes, {"light", "dark"})
        text_light = next(
            row for row in audit["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "light"
        )
        text_dark = next(
            row for row in audit["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "dark"
        )
        self.assertEqual(text_light["foreground"], "#0F172A")
        self.assertEqual(text_light["background"], "#FFFFFF")
        self.assertEqual(text_dark["background"], "#0F172A")
        self.assertEqual(text_dark["foreground"], "#F8FAFC")
        self.assertGreaterEqual(text_light["ratio"], AA_NORMAL)
        self.assertGreaterEqual(text_dark["ratio"], AA_NORMAL)

    def test_native_dark_and_derived_light_are_both_audited(self):
        audit = audit_design_system_contrast({
            "color_mode": "dark",
            "colors": DARK_COLORS,
        })
        modes = {row["mode"] for row in audit["pairs"]}
        self.assertEqual(modes, {"light", "dark"})
        text_dark = next(
            row for row in audit["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "dark"
        )
        text_light = next(
            row for row in audit["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "light"
        )
        self.assertEqual(text_dark["background"], "#0F172A")
        self.assertEqual(text_dark["foreground"], "#F8FAFC")
        self.assertEqual(text_light["background"], "#F8FAFC")
        self.assertEqual(text_light["foreground"], "#0F172A")

    def test_dark_native_palette_is_not_labeled_light_from_color_mode(self):
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": FINTECH_LIKE_COLORS,
        })
        modes = {row["mode"] for row in audit["pairs"]}
        self.assertEqual(modes, {"light", "dark"})
        backgrounds = _backgrounds_by_mode(audit)
        self.assertFalse(_palette_is_dark({"Background": backgrounds["light"]}))
        self.assertTrue(_palette_is_dark({"Background": backgrounds["dark"]}))
        self.assertNotEqual(backgrounds["light"], backgrounds["dark"])
        self.assertEqual(backgrounds["dark"], "#0F172A")
        self.assertEqual(backgrounds["light"], "#F8FAFC")
        for row in audit["pairs"]:
            if row["pair"] == "CTA text on CTA":
                continue
            is_dark_surface = _palette_is_dark({"Background": row["background"]})
            self.assertEqual(row["mode"] == "dark", is_dark_surface, row)

    def test_light_native_palette_is_not_labeled_dark_from_color_mode(self):
        audit = audit_design_system_contrast({
            "color_mode": "dark",
            "colors": LIGHT_COLORS,
        })
        backgrounds = _backgrounds_by_mode(audit)
        self.assertFalse(_palette_is_dark({"Background": backgrounds["light"]}))
        self.assertTrue(_palette_is_dark({"Background": backgrounds["dark"]}))
        self.assertEqual(backgrounds["light"], "#FFFFFF")
        self.assertNotEqual(backgrounds["light"], backgrounds["dark"])

    def test_light_explicit_dark_colors_do_not_duplicate_the_light_palette(self):
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": LIGHT_COLORS,
            "dark_colors": dict(LIGHT_COLORS),
        })
        backgrounds = _backgrounds_by_mode(audit)
        self.assertEqual(backgrounds["light"], "#FFFFFF")
        self.assertNotEqual(backgrounds["light"], backgrounds["dark"])
        self.assertTrue(_palette_is_dark({"Background": backgrounds["dark"]}))

    def test_unparseable_background_falls_back_to_color_mode(self):
        audit = audit_design_system_contrast({
            "color_mode": "dark",
            "colors": {
                "primary": "#60A5FA",
                "background": "not-a-hex",
                "foreground": "#F8FAFC",
                "text": "#F8FAFC",
                "border": "#334155",
            },
        })
        modes = {row["mode"] for row in audit["pairs"]}
        self.assertIn("light", modes)
        light_bg = _backgrounds_by_mode(audit)["light"]
        self.assertFalse(_palette_is_dark({"Background": light_bg}))

    def test_generated_fintech_banking_audits_real_light_and_dark_surfaces(self):
        result = generate_design_system(
            "fintech banking", "Ledger", contrast_audit=True
        )
        ds = result["design_system"]
        self.assertTrue(
            _palette_is_dark({"Background": ds["colors"]["background"]}),
            ds["colors"]["background"],
        )
        backgrounds = _backgrounds_by_mode(result["contrast_audit"])
        self.assertIn("light", backgrounds)
        self.assertIn("dark", backgrounds)
        self.assertFalse(_palette_is_dark({"Background": backgrounds["light"]}))
        self.assertTrue(_palette_is_dark({"Background": backgrounds["dark"]}))
        self.assertNotEqual(backgrounds["light"], backgrounds["dark"])

    def test_explicit_dark_colors_are_used_instead_of_derived(self):
        custom_dark = dict(DARK_COLORS)
        custom_dark["text"] = "#FEE2E2"
        custom_dark["foreground"] = "#FEE2E2"
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": LIGHT_COLORS,
            "dark_colors": custom_dark,
        })
        text_dark = next(
            row for row in audit["pairs"]
            if row["pair"] == "Text on Background" and row["mode"] == "dark"
        )
        self.assertEqual(text_dark["foreground"], "#FEE2E2")
        self.assertEqual(text_dark["background"], "#0F172A")

    def test_explicit_light_colors_fill_light_when_native_is_dark(self):
        custom_light = dict(LIGHT_COLORS)
        custom_light["background"] = "#FEF3C7"
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": FINTECH_LIKE_COLORS,
            "light_colors": custom_light,
        })
        backgrounds = _backgrounds_by_mode(audit)
        self.assertEqual(backgrounds["light"], "#FEF3C7")
        self.assertEqual(backgrounds["dark"], "#0F172A")

    def test_failing_pair_on_audit_includes_suggestion(self):
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": LIGHT_COLORS,
            "dark_colors": dict(LIGHT_COLORS),
        })
        primary_text = next(
            row for row in audit["pairs"]
            if row["pair"] == "Primary on Background" and row["mode"] == "light"
        )
        self.assertFalse(primary_text["wcag_aa"])
        self.assertIn("suggested_foreground", primary_text)
        self.assertGreaterEqual(
            _contrast_ratio(primary_text["suggested_foreground"], primary_text["background"]),
            primary_text["target_ratio"],
        )
        self.assertLess(_hue_delta(primary_text["foreground"], primary_text["suggested_foreground"]), 1.0)

    def test_summary_counts_match_pairs(self):
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": LIGHT_COLORS,
        })
        summary = audit["summary"]
        self.assertEqual(summary["total"], len(audit["pairs"]))
        self.assertEqual(summary["passed"], sum(1 for row in audit["pairs"] if row["wcag_aa"]))
        self.assertEqual(summary["failed"], summary["total"] - summary["passed"])
        self.assertEqual(
            summary["aa_pass_rate"],
            round(summary["passed"] / summary["total"], 4),
        )
        self.assertEqual(summary["all_passed"], summary["failed"] == 0)
        pair_names = {row["pair"] for row in audit["pairs"]}
        self.assertIn("Text on Background", pair_names)
        self.assertIn("Primary on Background", pair_names)
        self.assertIn("CTA text on CTA", pair_names)
        self.assertIn("Secondary on Background", pair_names)
        self.assertIn("Primary vs Background", pair_names)
        self.assertIn("CTA vs Background", pair_names)
        self.assertIn("Border vs Background", pair_names)

    def test_formatters_include_summary_and_suggestions(self):
        audit = audit_design_system_contrast({
            "color_mode": "light",
            "colors": LIGHT_COLORS,
            "dark_colors": dict(LIGHT_COLORS),
        })
        ascii_text = format_contrast_audit_ascii(audit)
        markdown = format_contrast_audit_markdown(audit)
        self.assertIn("Contrast Audit (WCAG 2.1)", ascii_text)
        self.assertIn("FAIL", ascii_text)
        self.assertIn("suggested", ascii_text)
        self.assertIn("## Contrast Audit (WCAG 2.1)", markdown)
        self.assertIn("| Pair | Mode | Foreground |", markdown)
        self.assertIn("light", markdown)
        self.assertIn("Primary on Background", markdown)


class TestGenerateDesignSystemContrastAudit(unittest.TestCase):
    def test_flag_off_leaves_output_and_return_shape_unchanged(self):
        plain = generate_design_system("saas dashboard", "Contrast Demo")
        self.assertNotIn("contrast_audit", plain)
        self.assertNotIn("Contrast Audit", plain["text"])

    def test_flag_on_appends_ascii_and_returns_audit(self):
        plain = generate_design_system("saas dashboard", "Contrast Demo")
        audited = generate_design_system(
            "saas dashboard", "Contrast Demo", contrast_audit=True
        )
        self.assertIn("contrast_audit", audited)
        self.assertTrue(audited["text"].startswith(plain["text"].rstrip()))
        self.assertIn("Contrast Audit (WCAG 2.1)", audited["text"])
        audit = audited["contrast_audit"]
        self.assertIn("summary", audit)
        self.assertIn("pairs", audit)
        modes = {row["mode"] for row in audit["pairs"]}
        self.assertEqual(modes, {"light", "dark"})

    def test_flag_on_appends_markdown(self):
        result = generate_design_system(
            "saas dashboard", "Contrast Demo",
            output_format="markdown", contrast_audit=True,
        )
        self.assertIn("## Contrast Audit (WCAG 2.1)", result["text"])

    def test_persist_without_flag_omits_contrast_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_design_system(
                "saas dashboard", "Persist Plain",
                persist=True, output_dir=tmp, force=True,
            )
            master = Path(result["persistence"]["master_file"]).read_text(encoding="utf-8")
            self.assertNotIn("Contrast Audit", master)

    def test_persist_with_flag_includes_contrast_table(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = generate_design_system(
                "saas dashboard", "Persist Audit",
                persist=True, output_dir=tmp, force=True, contrast_audit=True,
            )
            master = Path(result["persistence"]["master_file"]).read_text(encoding="utf-8")
            self.assertIn("## Contrast Audit (WCAG 2.1)", master)
            self.assertIn("| Pair | Mode | Foreground |", master)


class TestContrastAuditCli(unittest.TestCase):
    def test_contrast_audit_without_design_system_is_an_argparse_error(self):
        proc = _run_search("saas dashboard", "--contrast-audit")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--contrast-audit", proc.stderr)
        self.assertIn("--design-system", proc.stderr)

    def test_cli_ascii_includes_contrast_audit(self):
        proc = _run_search("saas dashboard", "--design-system", "--contrast-audit")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Contrast Audit (WCAG 2.1)", proc.stdout)
        self.assertIn("pairs", proc.stdout)

    def test_cli_markdown_includes_contrast_table(self):
        proc = _run_search(
            "saas dashboard", "--design-system", "--contrast-audit",
            "--format", "markdown",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("## Contrast Audit (WCAG 2.1)", proc.stdout)
        self.assertIn("| Pair | Mode | Foreground |", proc.stdout)

    def test_cli_json_includes_contrast_audit(self):
        proc = _run_search(
            "saas dashboard", "--design-system", "--contrast-audit", "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        payload = json.loads(proc.stdout)
        self.assertIn("design_system", payload)
        self.assertIn("contrast_audit", payload)
        audit = payload["contrast_audit"]
        self.assertIn("summary", audit)
        self.assertIn("pairs", audit)
        self.assertGreater(audit["summary"]["total"], 0)
        self.assertEqual(audit["summary"]["total"], len(audit["pairs"]))
        first = audit["pairs"][0]
        for key in ("pair", "foreground", "background", "ratio", "target_ratio",
                    "wcag_aa", "wcag_aaa", "level", "mode"):
            self.assertIn(key, first)
        self.assertIn(first["mode"], ("light", "dark"))
        self.assertIn(first["level"], ("AAA", "AA", "AA Large", "Fail"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
