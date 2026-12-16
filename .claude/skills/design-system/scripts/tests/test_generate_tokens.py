"""Check the starter colors emitted by the public token generator."""

import re
import subprocess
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
