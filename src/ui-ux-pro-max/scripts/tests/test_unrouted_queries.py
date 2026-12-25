"""Queries without --domain and without a routing keyword still reach their domain."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402
from core import detect_domain, search  # noqa: E402


class TestUnroutedQueries(unittest.TestCase):
    def test_common_needs_are_answered_from_the_domain_that_covers_them(self):
        cases = (
            ("error messages", "ux", "Issue", "Error Messages"),
            ("empty states", "ux", "Issue", "Empty States"),
            ("breadcrumbs", "ux", "Issue", "Breadcrumbs"),
            ("safe area", "web", "Issue", "Safe Area Insets"),
            ("candlestick", "chart", "Data Type", "Stock / Trading OHLC"),
            ("waitlist", "landing", "Pattern Name", "Waitlist/Coming Soon"),
            ("hebrew", "typography", "Font Pairing Name", "Hebrew Modern"),
            ("shopping cart", "icons", "Icon Name", "shopping-cart"),
        )
        for query, domain, field, expected in cases:
            with self.subTest(query=query):
                result = search(query)
                self.assertEqual(domain, result["domain"])
                self.assertEqual(core.CSV_CONFIG[domain]["file"], result["file"])
                self.assertTrue(result["auto_detected"])
                self.assertEqual(expected, result["results"][0][field])
                self.assertEqual(search(query, domain)["results"], result["results"])

    def test_off_topic_text_still_finds_nothing(self):
        for query in ("capital cities of europe", "recipes for lentil soup",
                      "boiling point of metals", "write a poem", "zzqqxx plmokn"):
            with self.subTest(query=query):
                result = search(query)
                self.assertEqual("style", result["domain"])
                self.assertEqual(0, result["count"])

    def test_other_domains_are_only_tried_when_the_query_gives_no_direction(self):
        cases = (
            ("error messages", "style"),   # the caller chose the domain
            ("waterfall", None),           # a routing keyword chose it (react)
            ("print", None),               # style already answers
        )
        for query, domain in cases:
            with self.subTest(query=query), mock.patch.object(
                    core, "_search_unrouted", side_effect=AssertionError("not expected")):
                search(query, domain)

    def test_routing_itself_is_unchanged(self):
        self.assertEqual("style", detect_domain("error messages"))
        self.assertEqual(("style", None), detect_domain("error messages", return_scores=True))

    def test_every_other_domain_but_the_font_catalog_is_tried_once(self):
        self.assertEqual(sorted(set(core.CSV_CONFIG) - {"style", "google-fonts"}),
                         sorted(core._UNROUTED_DOMAIN_ORDER))


if __name__ == "__main__":
    unittest.main()
