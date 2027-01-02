"""Slide searches must find two-letter words and plurals, as detect_domain does."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from slide_search_core import (  # noqa: E402
    BM25, CSV_CONFIG, DATA_DIR, _load_csv, detect_domain, search,
)

NAME_COLS = {domain: config["output_cols"][0] for domain, config in CSV_CONFIG.items()}
ENTRIES = [
    (domain, row[NAME_COLS[domain]])
    for domain, config in CSV_CONFIG.items()
    for row in _load_csv(DATA_DIR / config["file"])
]


def _names(query, domain=None):
    result = search(query, domain)
    return [row[NAME_COLS[result["domain"]]] for row in result["results"]]


@pytest.mark.parametrize("query", ["yc", "YC deck", "yc pitch deck"])
def test_yc_finds_the_yc_deck_first(query):
    assert _names(query)[0] == "YC Seed Deck"


@pytest.mark.parametrize("query", ["Q&A", "Q&A slide", "qa"])
def test_q_and_a_finds_its_layout_first(query):
    assert _names(query, "layout")[0] == "Q&A Slide"


@pytest.mark.parametrize(
    ("query", "domain", "expected"),
    [
        ("kpis", "chart", "KPI Card"),
        ("funnels", "chart", "Funnel Chart"),
        ("testimonials", "copy", "Social Proof"),
        ("pitches", "strategy", "Sales Pitch"),
        ("studies", "strategy", "Case Study Presentation"),
    ],
)
def test_plural_finds_the_entry_of_the_singular(query, domain, expected):
    assert detect_domain(query) == domain
    assert expected in _names(query)


@pytest.mark.parametrize(("domain", "name"), ENTRIES)
def test_every_entry_is_first_for_its_own_name_and_plural(domain, name):
    assert _names(name, domain)[0] == name
    assert _names(name + "s", domain)[0] == name


def test_plural_in_the_data_is_not_reduced():
    bm25 = BM25()
    bm25.fit(["investors deck", "investor pitch"])

    assert [idx for idx, score in bm25.score("investors") if score > 0] == [0]


def test_fillers_are_not_searched():
    assert BM25().tokenize("Pitch to a board on Q&A") == ["pitch", "board", "qa"]
