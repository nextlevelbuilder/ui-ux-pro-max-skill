"""Search treats the singular and plural of a word as the same word."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import core  # noqa: E402
from core import BM25, search, search_stack  # noqa: E402


def _index(*documents):
    index = BM25()
    index.fit(list(documents))
    return index


class TestNumberForms(unittest.TestCase):
    def test_a_query_finds_rows_written_in_the_other_number(self):
        cases = (
            ("modals", "modal", "ux", "Issue", "Modal Dialog Focus"),
            ("toasts", "toast", "ux", "Issue", "Toast Notifications"),
            ("tooltip", "tooltips", "ux", "Issue", "Safe Map Popup Content"),
            ("stars", "star", "icons", "Icon Name", "star"),
        )
        for query, written_as, domain, field, expected in cases:
            with self.subTest(query=query, domain=domain):
                result = search(query, domain)
                self.assertIn(expected, [row[field] for row in result["results"]])
                self.assertEqual(search(written_as, domain)["results"], result["results"])

    def test_stack_search_matches_the_other_number(self):
        plural = search_stack("modals", "vue")
        singular = search_stack("modal", "vue")
        self.assertGreater(plural["count"], 0)
        self.assertEqual(singular["results"], plural["results"])

    def test_regular_endings_are_matched_both_ways(self):
        for word, other in (("cards", "card"), ("libraries", "library"),
                            ("boxes", "box"), ("cases", "case"), ("switches", "switch")):
            for query, corpus in ((word, other), (other, word)):
                with self.subTest(query=query, corpus=corpus):
                    self.assertEqual(
                        (corpus, [f"{query}->{corpus}"]),
                        core._match_number_forms(query, _index(f"{corpus} text")))

    def test_words_the_data_already_has_are_left_alone(self):
        index = _index("card grid", "cards list")
        self.assertEqual(("Cards, grid!", []), core._match_number_forms("Cards, grid!", index))

    def test_words_that_only_look_like_a_plural_are_left_alone(self):
        for query, corpus in (("news", "new"), ("new", "news"), ("glasses", "glass"),
                              ("goods", "good"), ("canvas", "canv"), ("status", "statu"),
                              ("analysis", "analysi"), ("uses", "us"), ("css", "cs")):
            with self.subTest(query=query, corpus=corpus):
                self.assertEqual((query, []), core._match_number_forms(query, _index(corpus)))

    def test_diagnostics_name_the_word_that_was_matched(self):
        result = search("modals", "ux", diagnostics=True)
        self.assertIn("modals->modal", result["diagnostics"]["query_rewrites"])


if __name__ == "__main__":
    unittest.main()
