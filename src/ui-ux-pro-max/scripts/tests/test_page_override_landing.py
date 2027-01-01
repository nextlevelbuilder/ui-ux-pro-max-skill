import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from design_system import _APP_SHELL_PATTERN, _generate_intelligent_overrides, generate_design_system

APP_SHELL = {"pattern": {"name": _APP_SHELL_PATTERN["Pattern Name"]}}


class PageOverrideLandingTests(unittest.TestCase):
    def _sections(self, page_name, query, master=None):
        return _generate_intelligent_overrides(page_name, query, master or {})["layout"].get("Sections", "")

    def test_page_file_keeps_the_app_shell_of_master(self):
        """The #613 request: MASTER.md has the app shell, the page file must not undo it."""
        for page_name in ("dashboard", "help"):
            with self.subTest(page=page_name), tempfile.TemporaryDirectory() as tmp:
                generate_design_system(
                    "logistics operations admin dashboard", "Ops",
                    persist=True, page=page_name, output_dir=tmp, density=8,
                )
                root = Path(tmp) / "design-system" / "ops"
                master = (root / "MASTER.md").read_text(encoding="utf-8")
                page = (root / "pages" / f"{page_name}.md").read_text(encoding="utf-8")
                self.assertIn("App Shell", master)
                for marketing in ("**Sections:**", "Hero", "CTA Placement", "**Strategy:**"):
                    self.assertNotIn(marketing, page)
                self.assertIn("- **Max Width:**", page)
                self.assertIn("- No overrides — use Master colors", page)

    def test_page_added_later_follows_the_master_on_disk(self):
        """A kept MASTER.md counts, not the pattern of the run that adds the page."""
        for first, later, has_sections in ((8, None, False), (None, 8, True)):
            with self.subTest(first=first, later=later), tempfile.TemporaryDirectory() as tmp:
                generate_design_system("SaaS dashboard", "X", persist=True, output_dir=tmp, density=first)
                root = Path(tmp) / "design-system" / "x"
                master = (root / "MASTER.md").read_bytes()
                generate_design_system(
                    "SaaS dashboard", "X", persist=True, page="community", output_dir=tmp, density=later,
                )
                self.assertEqual((root / "MASTER.md").read_bytes(), master)
                page = (root / "pages" / "community.md").read_text(encoding="utf-8")
                self.assertEqual("**Sections:**" in page, has_sections)

    def test_app_screens_get_no_landing_sections(self):
        for page_name, query in (
            ("dashboard", "SaaS dashboard"),
            ("product-detail", "restaurant food ordering app"),
            ("search results", "ecommerce store"),
            ("Team Members", "social media app"),
            ("onboarding", "travel booking app"),
            ("support tickets", "CRM for sales team"),
            ("home-dashboard", "ecommerce store"),
            ("pricing settings", "ecommerce store"),
            ("landing page analytics", "SaaS dashboard"),
        ):
            with self.subTest(page=page_name, query=query):
                self.assertEqual(self._sections(page_name, query), "")

    def test_marketing_pages_keep_their_landing_sections(self):
        for page_name, query, expected in (
            ("landing", "logistics operations admin dashboard", "How it works"),
            ("Analytics Landing Page", "SaaS dashboard", "Smart CTA"),
            ("pricing-page", "SaaS dashboard", "Price comparison cards"),
            ("FAQ", "SaaS dashboard", "FAQ accordion"),
            ("coming-soon", "SaaS dashboard", "Hero with countdown"),
            ("product launch", "fitness app", "Hero with countdown"),
            ("newsletter signup", "SaaS dashboard", "Recent Issues/Archives"),
            ("blog-post", "ecommerce store", "Hero"),
        ):
            with self.subTest(page=page_name, query=query):
                self.assertIn(expected, self._sections(page_name, query))

    def test_names_shared_with_app_screens_follow_an_app_shell_master(self):
        query = "logistics operations admin dashboard"
        self.assertNotEqual(self._sections("community", query), "")
        self.assertEqual(self._sections("community", query, APP_SHELL), "")
        self.assertNotEqual(self._sections("pricing", query, APP_SHELL), "")

    def test_skipped_landing_row_leaves_the_layout_to_master(self):
        self.assertEqual(_generate_intelligent_overrides("onboarding", "fitness app", {})["layout"], {})


if __name__ == "__main__":
    unittest.main()
