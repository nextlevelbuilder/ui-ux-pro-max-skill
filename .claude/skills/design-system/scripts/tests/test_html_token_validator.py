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


def test_external_image_does_not_hide_other_hardcoded_values():
    css = (
        ".hero { background-image: url(https://images.pexels.com/p.jpg);"
        " color: #FF0000; font-family: Inter; }"
    )
    html = f'<link rel="stylesheet" href="design-tokens.css"><style>{css}</style>'
    result = validator.validate_html(html, Path("slide.html"))
    assert any("#FF0000" in e for e in result.errors)
    assert any("hardcoded font" in e for e in result.errors)


def test_overlay_in_the_same_declaration_as_an_external_image_passes():
    css = (
        ".hero { background: linear-gradient(135deg, #3B82F6CC, #10B98166),"
        " url('https://images.pexels.com/p.jpg'); }"
    )
    html = f'<link rel="stylesheet" href="design-tokens.css"><style>{css}</style>'
    assert validator.validate_html(html, Path("slide.html")).errors == []


@pytest.mark.parametrize("value", [
    "url('https://images.pexels.com/p.jpg;v=1') #FF0000",
    "url(https://images.pexels.com/p.jpg;v=1) #FF0000",
    "#FF0000 url(data:image/png;base64,AAAA), url('https://images.pexels.com/p.jpg')",
])
def test_semicolon_inside_a_url_does_not_end_the_declaration(value):
    def errors(css):
        html = f'<link rel="stylesheet" href="design-tokens.css"><style>{css}</style>'
        return validator.validate_html(html, Path("slide.html")).errors

    # The apostrophe in the comment must not be read as the start of a string
    css = f"/* don't */ .hero {{ background: {value}; "
    assert errors(css + "}") == []
    assert any("#00FF00" in e for e in errors(css + "color: #00FF00; content: 'x'; }"))
