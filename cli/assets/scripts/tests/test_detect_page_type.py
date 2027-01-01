import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from design_system import _detect_page_type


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


def test_authentication_page_names_with_spaces_and_hyphens():
    for name in ("Sign in", "sign-in", "Sign up", "sign-up", "Log in", "log-in"):
        assert _detect_page_type(name, []) == "Authentication"
    assert _detect_page_type("design inspiration", []) == "General"
