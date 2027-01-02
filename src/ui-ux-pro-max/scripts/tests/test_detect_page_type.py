import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from design_system import _detect_page_type, _generate_intelligent_overrides


def test_keywords_inside_other_words_do_not_match():
    assert _detect_page_type("author bio", []) == "General"
    assert _detect_page_type("release updates", []) == "General"
    assert _detect_page_type("system status", []) == "General"
    assert _detect_page_type("history", []) == "General"


def test_whole_words_and_plurals_still_match():
    assert _detect_page_type("auth", []) == "Authentication"
    assert _detect_page_type("blog posts", []) == "Blog / Article"
    assert _detect_page_type("products", []) == "Product Detail"
    assert _detect_page_type("user-settings", []) == "Settings / Profile"
    assert _detect_page_type("page not found", []) == "Empty State"


def test_page_name_wins_over_product_query():
    query = "SaaS analytics dashboard"
    expected = {
        "checkout": "Checkout / Payment",
        "login": "Authentication",
        "pricing": "Pricing / Plans",
        "user_settings": "Settings / Profile",
        "not-found": "Empty State",
    }
    for page_name, page_type in expected.items():
        overrides = _generate_intelligent_overrides(page_name, query, {})
        assert overrides["page_type"] == page_type, page_name


def test_query_still_decides_when_page_name_is_unknown():
    overrides = _generate_intelligent_overrides("main", "SaaS analytics dashboard", {})
    assert overrides["page_type"] == "Dashboard / Data View"
