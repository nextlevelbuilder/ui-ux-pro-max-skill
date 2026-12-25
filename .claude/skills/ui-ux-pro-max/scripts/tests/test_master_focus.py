"""The component CSS in MASTER.md keeps keyboard focus visible."""

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core import _load_csv, DATA_DIR  # noqa: E402
from design_system import (  # noqa: E402
    DesignSystemGenerator, _contrast_ratio, _derive_dark_palette,
    _derive_light_palette, format_master_md,
)

FOCUS_RULE = re.compile(
    r"((?:\.[\w-]+:focus-visible,?\s*)+)\{\s*outline: 3px solid (#[0-9A-Fa-f]{6});"
    r"\s*outline-offset: 2px;\s*\}")


class TestMasterFocus(unittest.TestCase):
    def test_every_control_has_a_focus_outline_that_stands_out(self):
        generator = DesignSystemGenerator()
        for query in ("SaaS dashboard light mode", "fintech banking app dark mode",
                      "beauty spa wellness"):
            with self.subTest(query=query):
                design_system = generator.generate(query)
                match = FOCUS_RULE.search(format_master_md(design_system))
                self.assertIsNotNone(match)
                for selector in (".btn-primary", ".btn-secondary", ".input"):
                    self.assertIn(f"{selector}:focus-visible", match.group(1))
                self.assertGreaterEqual(
                    _contrast_ratio(match.group(2), design_system["colors"]["background"]), 3.0)

    def test_no_component_removes_the_outline(self):
        master = format_master_md(DesignSystemGenerator().generate("SaaS dashboard"))
        self.assertNotRegex(master, r"outline:\s*(?:none|0)\b")

    def test_ring_color_keeps_three_to_one_in_every_palette_and_mode(self):
        for palette in _load_csv(DATA_DIR / "colors.csv"):
            for mode in (palette, _derive_dark_palette(palette), _derive_light_palette(palette)):
                with self.subTest(product=palette["Product Type"],
                                  derived=mode.get("_mode_derivation", "")):
                    self.assertGreaterEqual(
                        _contrast_ratio(mode["Ring"], mode["Background"]), 3.0)

    def test_missing_ring_falls_back_to_the_primary_color(self):
        design_system = DesignSystemGenerator().generate("SaaS dashboard")
        design_system["colors"] = {**design_system["colors"], "ring": "", "primary": "#123456"}
        self.assertEqual("#123456", FOCUS_RULE.search(format_master_md(design_system)).group(2))


if __name__ == "__main__":
    unittest.main()
