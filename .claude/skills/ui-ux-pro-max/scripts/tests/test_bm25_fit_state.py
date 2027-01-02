#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BM25.fit() must reset derived index state before rebuilding it."""

import math
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from core import BM25  # noqa: E402


class BM25FitStateTests(unittest.TestCase):
    def test_refit_replaces_document_frequencies_and_idf(self):
        index = BM25()
        index.fit(["button", "dialog", "menu"])
        first_idf = math.log((3 - 1 + 0.5) / (1 + 0.5) + 1)
        self.assertAlmostEqual(index.idf["button"], first_idf)
        first_score = index.score("button")

        index.fit(["button", "dialog", "menu"])
        self.assertEqual(index.doc_freqs["button"], 1)
        self.assertAlmostEqual(index.idf["button"], first_idf)
        self.assertEqual(index.score("button"), first_score)

        index.fit(["button"])
        self.assertEqual(index.doc_freqs["button"], 1)
        self.assertAlmostEqual(index.idf["button"], math.log(1 / 3 + 1))
        self.assertGreater(index.score("button")[0][1], 0)

    def test_refit_with_empty_corpus_clears_everything(self):
        index = BM25()
        index.fit(["button", "dialog", "menu"])
        index.fit([])
        self.assertEqual(index.N, 0)
        self.assertEqual(index.corpus, [])
        self.assertEqual(index.doc_lengths, [])
        self.assertEqual(index.avgdl, 0)
        self.assertEqual(index.idf, {})
        self.assertEqual(dict(index.doc_freqs), {})
        self.assertEqual(index._term_freqs, [])
        self.assertEqual(index.score("button"), [])

    def test_blank_documents_do_not_divide_by_zero(self):
        index = BM25()
        index.fit(["!!!", "   ", "---"])
        self.assertEqual(index.avgdl, 1.0)
        self.assertEqual(index.score("button"), [(0, 0), (1, 0), (2, 0)])


if __name__ == "__main__":
    unittest.main()
