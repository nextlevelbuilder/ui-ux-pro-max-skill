"""cip and logo detect_domain must not match short keywords inside longer words."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def cip():
    return _load("cip_core_under_test", "cip/core.py")


@pytest.fixture(scope="module")
def logo():
    return _load("logo_core_under_test", "logo/core.py")


def test_cip_keyword_inside_a_longer_word_is_not_a_hit(cip):
    # "car" is inside "healthcare"; the query is about an industry
    assert cip.detect_domain("healthcare clinic") == "industry"


def test_logo_keyword_inside_a_longer_word_is_not_a_hit(logo):
    # "red" is inside "shared"; the query is about an industry
    assert logo.detect_domain("education shared platform") == "industry"


def test_whole_words_and_plurals_still_match(cip, logo):
    assert cip.detect_domain("business cards") == "deliverable"
    assert cip.detect_domain("tech startup") == "industry"
    assert logo.detect_domain("blue palette") == "color"
    assert logo.detect_domain("real estate") == "industry"


def test_logo_hash_still_signals_a_color(logo):
    assert logo.detect_domain("#3b82f6") == "color"


@pytest.mark.parametrize("query", ["technology company", "fintech startup", "fashionable"])
def test_longer_keywords_still_match_related_words(cip, logo, query):
    assert cip.detect_domain(query) == "industry"
    assert logo.detect_domain(query) == "industry"
