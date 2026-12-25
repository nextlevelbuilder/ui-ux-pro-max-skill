import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import search


class WebGuidanceTests(unittest.TestCase):
    def test_visible_and_offscreen_images(self):
        rule = search("LCP fetchpriority", "ux", 1)["results"][0]
        hero = rule["Code Example Good"]
        self.assertIn("fetchpriority='high'", hero)
        self.assertNotIn("loading='lazy'", hero)
        self.assertIn("offscreen", rule["Do"])
        for attr in ("width=", "height="):
            self.assertIn(attr, hero)
        responsive = search("responsive images srcset", "ux", 1)["results"][0]
        self.assertIn("sizes=", responsive["Code Example Good"])
