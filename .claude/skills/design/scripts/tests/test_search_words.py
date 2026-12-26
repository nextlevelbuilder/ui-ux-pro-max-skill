"""cip and logo searches must find two-letter words and plurals."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent


def _load(script):
    spec = importlib.util.spec_from_file_location(f"{script}_core_search_words", SCRIPTS / script / "core.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


CORES = {script: _load(script) for script in ("cip", "logo")}


def _first(script, query, domain):
    core = CORES[script]
    results = core.search(query, domain, 1)["results"]
    return results[0][core.CSV_CONFIG[domain]["output_cols"][0]] if results else None


@pytest.mark.parametrize(
    ("script", "query", "domain", "expected"),
    [
        ("logo", "3D logo", "style", "3D/Isometric"),
        ("logo", "AI", "color", "Tech Gradient"),
        ("cip", "ID card", "deliverable", "ID Badge"),
    ],
)
def test_two_letter_words_are_searched(script, query, domain, expected):
    assert _first(script, query, domain) == expected


@pytest.mark.parametrize(
    ("script", "query", "domain", "expected"),
    [
        ("cip", "business cards", "deliverable", "Business Card"),
        ("cip", "business cards for a coffee shop", "deliverable", "Business Card"),
        ("cip", "folders", "deliverable", "Folder"),
        ("cip", "hotels", "industry", "Hospitality"),
        ("logo", "restaurants", "industry", "Food Restaurant"),
        ("logo", "bakeries", "industry", "Bakery"),
    ],
)
def test_plural_finds_the_entry_of_the_singular(script, query, domain, expected):
    assert _first(script, query, domain) == expected


@pytest.mark.parametrize(
    ("script", "query", "domain", "expected"),
    [
        ("logo", "logo with my initials", "style", "Lettermark"),
        ("logo", "logo for luxury brands", "style", "Monogram Luxury"),
        ("cip", "signs", "deliverable", "Wayfinding Signage"),
        # One row has "homes" and one has "home".
        ("logo", "homes", "industry", "Real Estate"),
    ],
)
def test_plural_is_kept_unless_the_singular_is_in_more_rows(script, query, domain, expected):
    assert _first(script, query, domain) == expected


def test_cip_brief_includes_the_deliverables_listed_in_the_plural():
    # The Healthcare row lists "Staff uniforms ID badges signage".
    brief = CORES["cip"].get_cip_brief("Demo", "healthcare")

    assert "ID Badge" in [d["Deliverable"] for d in brief["recommended_deliverables"]]


@pytest.mark.parametrize("script", ["cip", "logo"])
def test_two_letter_fillers_are_not_searched(script):
    assert CORES[script].BM25().tokenize("Logo on a box") == ["logo", "box"]


@pytest.mark.parametrize(
    ("script", "query", "domain", "expected"),
    [
        # The Envelope row says "business" and "cards", the Vintage Badge row "Coffee shops".
        ("cip", "business card", "deliverable", "Business Card"),
        ("cip", "business card letterhead", "deliverable", "Business Card"),
        ("cip", "business card for a coffee shop", "deliverable", "Business Card"),
        # The Banner Stand row says "roll up".
        ("cip", "pop up booth", "deliverable", "Trade Show Booth"),
        ("logo", "minimalist logo for a coffee shop", "style", "Minimalist"),
        ("logo", "wordmark for a news site", "style", "Wordmark Script"),
    ],
)
def test_singular_searches_keep_their_entry(script, query, domain, expected):
    assert _first(script, query, domain) == expected
