"""Check the CSS emitted by the public token generator."""

import json
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


SKILL = Path(__file__).resolve().parents[2]


def luminance(hex_color):
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


class StarterColorsTest(unittest.TestCase):
    def test_generated_light_and_dark_colors(self):
        css = subprocess.check_output(
            [
                "node", str(SKILL / "scripts/generate-tokens.cjs"),
                "--config", str(SKILL / "templates/design-tokens-starter.json"),
            ],
            encoding="utf-8",
        )
        root = {}
        dark = {}
        for selector, block in re.findall(r"^(:root|\.dark)\s*\{([^}]+)\}", css, re.MULTILINE):
            declarations = root if selector == ":root" else dark
            declarations.update(re.findall(r"(--[\w-]+):\s*([^;]+);", block))

        # A .dark element inherits the root defaults and supplies its overrides.
        for name, light, themed in [
            ("--card-bg", "#FFFFFF", "#111827"),
            ("--color-foreground", "#111827", "#F9FAFB"),
            ("--color-secondary", "#F3F4F6", "#1F2937"),
            ("--color-secondary-foreground", "#111827", "#F9FAFB"),
            ("--card-border", "#E5E7EB", "#1F2937"),
            ("--input-bg", "#F9FAFB", "#030712"),
            ("--button-bg", "#2563EB", "#2563EB"),
        ]:
            with self.subTest(token=name):
                self.assertEqual(root[name], light)
                self.assertEqual(dark.get(name, root[name]), themed)

        for scope, colors in [("light", root), ("dark", {**root, **dark})]:
            for text, background in [
                ("--color-foreground", "--card-bg"),
                ("--color-secondary-foreground", "--color-secondary"),
            ]:
                with self.subTest(scope=scope, background=background):
                    low, high = sorted((luminance(colors[text]), luminance(colors[background])))
                    self.assertGreaterEqual((high + 0.05) / (low + 0.05), 4.5)


class ReferenceTest(unittest.TestCase):
    def test_references_inside_a_longer_value(self):
        tokens = {
            "primitive": {
                "color": {
                    "blue": {"$value": "#2563EB"},
                    "gray": {"$value": "#E5E7EB"},
                    "slate": {"$value": "#1F2937"},
                },
                "spacing": {"none": {"$value": 0}, "2": {"$value": "0.5rem"}},
                "font": {"symbol": {"$value": "'A$&B'"}},
            },
            "semantic": {
                "color": {
                    "primary": {"$value": "{primitive.color.blue}"},
                    "border": {"$value": "{primitive.color.gray}"},
                },
                "outline": {"$value": "1px solid {semantic.color.border}"},
            },
            "component": {
                "input": {"padding": {"$value": "{primitive.spacing.none} {primitive.spacing.2}"}},
                "card": {
                    "border": {"$value": "{semantic.outline}"},
                    "shadow": {"$value": "0 0 0 3px {semantic.color.primary}, 0 1px 2px #000"},
                },
                "hero": {"bg": {"$value": "linear-gradient({semantic.color.primary}, {semantic.color.border})"}},
                "text": {"font": {"$value": "{primitive.font.symbol}, serif"}},
                "typo": {"border": {"$value": "1px solid {semantic.color.missing}"}},
            },
            "dark": {"semantic": {"color": {"border": {"$value": "{primitive.color.slate}"}}}},
        }
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "tokens.json"
            config.write_text(json.dumps(tokens), encoding="utf-8")
            css = subprocess.check_output(
                ["node", str(SKILL / "scripts/generate-tokens.cjs"), "--config", str(config)],
                encoding="utf-8",
            )
        light, _, dark = css.partition("/* === DARK MODE === */")
        for scope, block, name, value in [
            ("light", light, "--input-padding", "0 0.5rem"),
            ("light", light, "--card-border", "1px solid #E5E7EB"),
            ("light", light, "--card-shadow", "0 0 0 3px #2563EB, 0 1px 2px #000"),
            ("light", light, "--hero-bg", "linear-gradient(#2563EB, #E5E7EB)"),
            ("light", light, "--text-font", "'A$&B', serif"),
            # An unknown reference stays as written.
            ("light", light, "--typo-border", "1px solid {semantic.color.missing}"),
            ("dark", dark, "--card-border", "1px solid #1F2937"),
            ("dark", dark, "--hero-bg", "linear-gradient(#2563EB, #1F2937)"),
        ]:
            with self.subTest(scope=scope, token=name):
                self.assertIn(f"  {name}: {value};\n", block)
        self.assertNotIn("--card-shadow", dark)

    def test_reference_to_a_zero_or_empty_value(self):
        # A numeric 0 and "" are values like any other: a reference to them,
        # in the light or the dark theme, must not print the token object.
        tokens = {
            "primitive": {
                "layer": {"base": {"$type": "number", "$value": 0}},
                "opacity": {
                    "none": {"$type": "number", "$value": 0},
                    "half": {"$type": "number", "$value": 0.5},
                },
                "font": {"features": {"$type": "string", "$value": ""}},
            },
            "semantic": {
                "z": {
                    "base": {"$value": "{primitive.layer.base}"},
                    "page": {"$value": "{semantic.z.base}"},
                },
                "overlay": {"dim": {"$value": "{primitive.opacity.half}"}},
                "text": {"features": {"$value": "{primitive.font.features}"}},
            },
            "dark": {"semantic": {"overlay": {"dim": {"$value": "{primitive.opacity.none}"}}}},
        }
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "tokens.json"
            config.write_text(json.dumps(tokens), encoding="utf-8")
            css = subprocess.check_output(
                ["node", str(SKILL / "scripts/generate-tokens.cjs"), "--config", str(config)],
                encoding="utf-8",
            )
        light, _, dark = css.partition("/* === DARK MODE === */")
        declaration = r"(--[\w-]+):\s*([^;]*);"
        light_values, dark_values = dict(re.findall(declaration, light)), dict(re.findall(declaration, dark))
        self.assertEqual(light_values.get("--z-base"), "0")
        self.assertEqual(light_values.get("--z-page"), "0")
        self.assertEqual(light_values.get("--text-features"), "")
        self.assertEqual(light_values.get("--overlay-dim"), "0.5")
        self.assertEqual(dark_values.get("--overlay-dim"), "0")
