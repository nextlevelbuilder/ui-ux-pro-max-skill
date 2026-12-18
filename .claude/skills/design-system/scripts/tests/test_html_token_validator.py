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


def _font_errors(css):
    html = '<link rel="stylesheet" href="design-tokens.css">' f"<style>{css}</style>"
    result = validator.validate_html(html, Path("slide.html"))
    return [e for e in result.errors if "hardcoded font" in e]


@pytest.mark.parametrize(
    "declaration",
    [
        "font-family: 'Space Grotesk';",  # the WRONG example in SKILL.md
        'font-family: "Inter";',
        "font-family: Inter, sans-serif;",
        "font-family: Georgia;",
        pytest.param("font-family:\n    'Inter',\n    sans-serif;", id="next-line-stack"),
    ],
)
def test_font_family_without_a_token_is_flagged(declaration):
    assert _font_errors(f"h1 {{ {declaration} }}")


def test_font_family_in_an_inline_style_is_flagged():
    html = (
        '<link rel="stylesheet" href="design-tokens.css">'
        "<h1 style=\"font-family: 'Space Grotesk'\">Title</h1>"
    )
    result = validator.validate_html(html, Path("slide.html"))
    assert any("hardcoded font in inline style" in e for e in result.errors)


@pytest.mark.parametrize(
    "declaration",
    [
        "font-family: var(--typography-font-heading);",
        "font-family:var(--typography-font-body), sans-serif;",
        "font-family: inherit;",
    ],
)
def test_font_family_from_a_token_or_keyword_passes(declaration):
    assert _font_errors(f"h1 {{ {declaration} }}") == []


def test_font_face_rule_may_name_its_family():
    face = "@font-face { font-family: 'Space Grotesk'; src: url(sg.woff2); }"
    assert _font_errors(face + " h1 { font-family: var(--typography-font-heading); }") == []
    # Only the @font-face block is exempt, not the rules after it.
    assert len(_font_errors(face + " h1 { font-family: 'Space Grotesk'; }")) == 1
