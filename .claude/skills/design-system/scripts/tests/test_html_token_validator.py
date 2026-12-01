import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "html-token-validator.py"
spec = importlib.util.spec_from_file_location("html_token_validator", SCRIPT)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)


@pytest.mark.parametrize("font", ["Inter", "Lato", "Raleway", "Merriweather", "Barlow"])
@pytest.mark.parametrize("quote", ["'", '"'])
def test_hardcoded_font_is_flagged(font, quote):
    html = (
        '<link rel="stylesheet" href="design-tokens.css">'
        f"<style>body {{ font-family: {quote}{font}{quote}, sans-serif; }}</style>"
    )
    result = validator.validate_html(html, Path("slide.html"))
    assert any("hardcoded font" in e for e in result.errors)
