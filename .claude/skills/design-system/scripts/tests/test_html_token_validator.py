import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "html-token-validator.py"
spec = importlib.util.spec_from_file_location("html_token_validator", SCRIPT)
validator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validator)

GENERATOR = SCRIPT.parent / "generate-slide.py"
gen_spec = importlib.util.spec_from_file_location("generate_slide", GENERATOR)
generator = importlib.util.module_from_spec(gen_spec)
gen_spec.loader.exec_module(generator)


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


def _hex_errors(body):
    html = '<link rel="stylesheet" href="design-tokens.css">' + body
    result = validator.validate_html(html, Path("slide.html"))
    return [e for e in result.errors if "hex color" in e]


@pytest.mark.parametrize("ref", ["&#9670;", "&#10003;", "&#169;", "&#8212;"])
def test_numeric_character_reference_is_not_a_hex_color(ref):
    assert _hex_errors(f'<div style="font-size: 80px;">{ref}</div>') == []


@pytest.mark.parametrize("color", ["#FF0000", "#3B82F6"])
def test_hex_color_next_to_a_character_reference_is_still_flagged(color):
    errors = _hex_errors(f'<div style="color: {color};">&#9670;</div>')
    assert errors == [f"Hardcoded hex color in inline style: {color}"]


def test_generated_solution_slide_passes():
    # generate-slide.py draws the solution slide's diamond as &#9670; next to an inline style.
    html = generator.generate_deck([{"type": "solution"}], "Deck")
    result = validator.validate_html(html, Path("deck.html"))
    assert result.errors == []


@pytest.mark.parametrize(
    "attribute",
    [
        "style='color: #abc'",
        'STYLE = "color: #abc"',
        'style="' + "padding: var(--space-1); " * 5 + 'color: #abc"',
    ],
)
def test_inline_color_is_checked_throughout_the_attribute(attribute):
    assert _hex_errors(f"<span {attribute}>Title</span>") == [
        "Hardcoded hex color in inline style: #abc"
    ]


def test_inline_style_does_not_turn_nearby_text_or_attributes_into_css():
    html = '<a style="color: var(--color-link)" href="#abc">Issue #123</a>'
    assert _hex_errors(html) == []


def test_fallback_only_exempts_the_attribute_that_uses_it():
    html = '<i style="color: var(--color-link, #abc)"></i><b style="color: #abc">Title</b>'
    assert _hex_errors(html) == ["Hardcoded hex color in inline style: #abc"]


def test_style_markup_in_comments_and_script_strings_is_ignored():
    html = """<!-- <span style="color: #abc"> -->
    <script>const sample = '<b style="color: #def">';</script>
    <style>b { color: #123; }</style>"""
    assert _hex_errors(html) == ["Hardcoded hex color in <style>: #123"]


def _errors(body):
    html = '<link rel="stylesheet" href="design-tokens.css">' + body
    result = validator.validate_html(html, Path("slide.html"))
    return result.errors


@pytest.mark.parametrize("css", [
    "h1 { FONT-FAMILY: 'Inter'; }",
    "h1 { Font-Family: Georgia, serif; }",
])
def test_uppercase_hardcoded_font_is_flagged(css):
    assert _font_errors(css)


def test_uppercase_font_family_token_and_keywords_pass():
    assert _font_errors("h1 { font-family: VAR(--typography-font-heading); }") == []
    assert _font_errors("h1 { FONT-FAMILY: INHERIT; }") == []
    assert _font_errors("h1 { font-family: Var(--typography-font-body, sans-serif); }") == []


def test_uppercase_inline_hardcoded_font_is_flagged():
    errors = _errors('<h1 style="FONT-FAMILY: \'Space Grotesk\'">Title</h1>')
    assert any("hardcoded font in inline style" in error for error in errors)


def test_uppercase_font_face_rule_is_exempt():
    face = "@FONT-FACE { font-family: 'Space Grotesk'; src: url(sg.woff2); }"
    assert _font_errors(face + " h1 { font-family: var(--typography-font-heading); }") == []
    assert len(_font_errors(face + " h1 { font-family: 'Space Grotesk'; }")) == 1


@pytest.mark.parametrize("declaration, description", [
    ("color: RGB(255, 0, 0);", "rgb color"),
    ("color: RGBA(0, 0, 0, 0.5);", "rgba color"),
    ("color: HSL(210, 50%, 40%);", "hsl color"),
    ("color: HSLA(210, 50%, 40%, 0.5);", "hsl color"),
])
def test_color_functions_are_case_insensitive(declaration, description):
    errors = _errors(f'<span style="{declaration}">Title</span>')
    assert any(f"Hardcoded {description} in inline style" in error for error in errors)


@pytest.mark.parametrize("markup, expected", [
    ('<svg><rect fill="#FF0000"/></svg>', "Hardcoded hex color in fill attribute: #FF0000"),
    ('<svg><rect stroke="rgb(1,2,3)"/></svg>', "Hardcoded rgb color in stroke attribute: rgb(1,2,3)"),
    ('<svg><stop stop-color="hsl(210, 50%, 40%)"/></svg>',
     "Hardcoded hsl color in stop-color attribute: hsl(210, 50%, 40%)"),
    ('<svg><rect FILL="#abcdef"/></svg>', "Hardcoded hex color in fill attribute: #abcdef"),
    ('<body bgcolor="#ffffff"></body>', "Hardcoded hex color in bgcolor attribute: #ffffff"),
    ('<font color="#123456">x</font>', "Hardcoded hex color in color attribute: #123456"),
])
def test_color_attributes_are_flagged(markup, expected):
    assert expected in _errors(markup)


@pytest.mark.parametrize("markup", [
    '<svg><rect fill="currentColor"/></svg>',
    '<svg><rect fill="none" stroke="none"/></svg>',
    '<svg><rect fill="url(#abcdef)"/></svg>',
    "<svg><rect fill=\"url('#abcdefff')\"/></svg>",
    '<svg><rect fill="var(--color-primary)"/></svg>',
    '<svg><rect fill="var(--color-primary, #abc)"/></svg>',
    '<svg><defs><linearGradient id="abcdef"></linearGradient></defs></svg>',
    '<a href="#abc">Jump</a>',
    '<div id="def" data-fill="#123456">x</div>',
])
def test_color_attribute_references_are_not_flagged(markup):
    assert [error for error in _errors(markup) if "color" in error] == []
