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


@pytest.mark.parametrize(
    "color, description",
    [
        ("rgb(255 0 0)", "rgb color"),
        ("rgb(10 20 30 / 0.5)", "rgb color"),
        ("rgba(10 20 30/50%)", "rgba color"),
        ("rgba(10 20 30)", "rgba color"),
        ("rgb(100% 0% 20% / .5)", "rgb color"),
        ("rgb(59 130 246)", "rgb color"),  # Brand exceptions require alpha.
        ("rgba(245 158 110 / .5)", "rgba color"),  # Not the allowed 245 158 11.
        ("rgb(10, 20, 30)", "rgb color"),
        ("rgba(10, 20, 30, 0.5)", "rgba color"),
    ],
)
def test_rgb_literals_are_flagged_in_styles_and_attributes(color, description):
    html = (
        '<link rel="stylesheet" href="design-tokens.css">'
        f'<style>p {{ color: {color} }}</style><p style="background: {color}"></p>'
    )
    result = validator.validate_html(html, Path("slide.html"))
    assert result.errors == [
        f"Hardcoded {description} in <style>: {color}",
        f"Hardcoded {description} in inline style: {color}",
    ]


@pytest.mark.parametrize("color", ["rgba(59, 130, 246, .5)", "rgb(59 130 246 / 0.5)", "rgba(59 130 246/50%)"])
def test_transparent_brand_colors_are_allowed(color):
    html = f'<link href="design-tokens.css"><p style="color: {color}"></p>'
    result = validator.validate_html(html, Path("slide.html"), verbose=True)
    assert result.errors == []
    assert f"Allowed brand rgba: {color}" in result.warnings


def test_modern_rgb_in_scripts_and_token_fallbacks_is_allowed():
    html = """<link href="design-tokens.css">
    <script>const color = "rgb(255 0 0)";</script>
    <style>p { color: var(--color-link, rgba(10 20 30 / 50%)); }</style>
    <span style="color: rgb(var(--channels) / .5)"></span>"""
    result = validator.validate_html(html, Path("slide.html"), verbose=True)
    assert result.errors == []
    assert "Allowed in <script>: rgb(255 0 0)" in result.warnings
