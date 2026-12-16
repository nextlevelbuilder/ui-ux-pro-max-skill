#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for Brazilian Portuguese search aliases.

Verifies that common Portuguese product queries resolve with and without
accents, that words with another meaning in English are left alone, and that
no alias rewrites the English data the search index is built from.

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import csv
import re
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SCRIPTS_DIR.parent / "data"
sys.path.insert(0, str(SCRIPTS_DIR))

from core import _SYNONYMS, _normalize, _synonym_rule, detect_domain, search  # noqa: E402

PRODUCT_QUERIES = {
    "loja virtual": "E-commerce",
    "comércio eletrônico": "E-commerce",
    "análise de dados": "Analytics Dashboard",
    "finanças pessoais": "Personal Finance Tracker",
    "clínica médica": "Medical Clinic",
    "consultório odontológico": "Dental Practice",
    "clínica veterinária": "Veterinary Clinic",
    "farmácia": "Pharmacy/Drug Store",
    "escritório de advocacia": "Legal Services",
    "seguradora": "Insurance Platform",
    "imobiliária": "Real Estate/Property",
    "agência de viagens": "Travel/Tourism Agency",
    "pousada": "Hotel/Hospitality",
    "restaurante": "Restaurant/Food Service",
    "academia de ginástica": "Fitness/Gym App",
    "salão de beleza": "Beauty/Spa/Wellness Service",
    "curso online": "Online Course/E-learning",
    "inteligência artificial": "AI/Chatbot Platform",
    "rede social": "Social Media App",
    "portfólio": "Portfolio/Personal",
    "emissão de nota fiscal": "Invoice & Billing Tool",
    "controle de estoque": "Inventory & Stock Management",
}


def _top_product(query):
    result = search(query, domain="product", max_results=3)
    return result["results"][0]["Product Type"] if result["count"] else None


def _portuguese_keys():
    """Alias keys from the Portuguese block of _SYNONYMS (they all follow the Japanese ones)."""
    keys = list(_SYNONYMS)
    return keys[keys.index("loja virtual"):]


class TestPortugueseProductSearchAliases(unittest.TestCase):
    def test_portuguese_product_queries_find_the_matching_product(self):
        for query, expected in PRODUCT_QUERIES.items():
            with self.subTest(query=query):
                self.assertEqual(_top_product(query), expected)

    def test_unaccented_spelling_matches_the_accented_one(self):
        pairs = [
            ("comércio eletrônico", "comercio eletronico"),
            ("clínica médica", "clinica medica"),
            ("imobiliária", "imobiliaria"),
            ("análise de dados", "analise de dados"),
            ("salão de beleza", "salao de beleza"),
        ]
        for accented, plain in pairs:
            with self.subTest(query=plain):
                self.assertEqual(_top_product(plain), _top_product(accented))

    def test_longer_queries_and_auto_domain_routing(self):
        self.assertEqual(_top_product("loja virtual de roupas"), "E-commerce")
        self.assertEqual(detect_domain("loja virtual"), "product")
        self.assertEqual(detect_domain("imobiliária"), "product")

    def test_words_with_another_meaning_in_english_are_not_rewritten(self):
        self.assertEqual(_normalize("portfolio"), "portfolio")
        self.assertEqual(_normalize("academia"), "academia")
        self.assertEqual(_normalize("hospital"), "hospital")
        self.assertEqual(_normalize("banco de dados"), "database")
        self.assertNotIn("banking", _normalize("banco de dados"))

    def test_unrelated_portuguese_query_abstains(self):
        self.assertEqual(search("previsão do tempo", domain="product", max_results=3)["count"], 0)

    def test_aliases_never_rewrite_the_english_data(self):
        patterns = [re.compile(_synonym_rule(key, "")[0], re.IGNORECASE) for key in _portuguese_keys()]
        for path in sorted(DATA_DIR.rglob("*.csv")):
            with path.open(encoding="utf-8", newline="") as handle:
                text = " ".join(" ".join(row) for row in csv.reader(handle)).lower()
            for pattern in patterns:
                with self.subTest(file=path.name, alias=pattern.pattern):
                    self.assertIsNone(pattern.search(text))


if __name__ == "__main__":
    unittest.main(verbosity=2)
