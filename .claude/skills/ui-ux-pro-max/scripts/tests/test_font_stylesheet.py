import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import search
from design_system import DesignSystemGenerator, format_markdown
from search import format_output


class FontStylesheetTests(unittest.TestCase):
    def test_stylesheet_in_rendered_guidance(self):
        result = search("elegant", "typography", 1)
        row = result["results"][0]
        self.assertIn("CSS Import", row)
        self.assertIn(row["HTML Link"], format_output(result))
        self.assertNotIn("@import", format_output(result))
        system = DesignSystemGenerator().generate("SaaS")
        self.assertIn("css_import", system["typography"])
        rendered = format_markdown(system)
        self.assertIn("<link rel='stylesheet'", rendered)
        self.assertIn("&amp;display=swap", rendered)
        self.assertNotIn("@import", rendered)
