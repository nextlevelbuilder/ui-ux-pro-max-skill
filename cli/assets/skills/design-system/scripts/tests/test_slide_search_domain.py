"""detect_domain must match keywords as whole words, not substrings."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from slide_search_core import detect_domain  # noqa: E402


def test_substring_does_not_trigger_domain():
    # "pas" is inside "passion" and "bar" inside "barrier"; neither is a keyword hit
    assert detect_domain("passion barrier") == "strategy"


def test_whole_word_still_matches():
    assert detect_domain("bar chart of revenue") == "chart"
    assert detect_domain("AIDA formula") == "copy"
    assert detect_domain("investor pitch") == "strategy"


def test_plural_forms_still_match():
    assert detect_domain("charts") == "chart"
    assert detect_domain("testimonials") == "copy"
    assert detect_domain("slides columns") == "layout"
