"""The synonym prefilter must agree with the individual substitution rules."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core


class TestSynonymCandidates(unittest.TestCase):
    def test_matches_individual_rules_at_word_and_script_boundaries(self):
        for alias in core._SYNONYMS:
            for text in (alias, f"({alias.upper()})", f"x{alias}2", f"新{alias}案"):
                with self.subTest(text=text):
                    expected = any(rule.search(text) for rule, _ in core._SYNONYM_RULES)
                    self.assertEqual(bool(core._SYNONYM_CANDIDATE_RE.search(text)), expected)

    def test_keeps_context_sensitive_cjk_boundaries(self):
        for text in ("供电商", "供電商", "specサイト"):
            self.assertIsNone(core._SYNONYM_CANDIDATE_RE.search(text), text)
        for text in ("提供电商", "提供電商", "ECサイト"):
            self.assertIsNotNone(core._SYNONYM_CANDIDATE_RE.search(text), text)
