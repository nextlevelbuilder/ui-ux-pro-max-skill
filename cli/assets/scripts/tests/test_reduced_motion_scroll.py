import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import search


class WebGuidanceTests(unittest.TestCase):
    def test_smooth_scroll_respects_motion_preferences(self):
        rule = search("smooth scroll", "ux", 1)["results"][0]
        self.assertIn("prefers-reduced-motion: no-preference", rule["Code Example Good"])
        self.assertNotIn("<a href", rule["Code Example Bad"])
