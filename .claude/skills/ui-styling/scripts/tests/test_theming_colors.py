"""The theming page must show colors that work in projects made by `shadcn init`."""

import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "references" / "shadcn-theming.md"


def _blocks(language):
    text = PAGE.read_text(encoding="utf-8")
    return "\n".join(re.findall(rf"^```{language}\n(.*?)^```", text, re.M | re.S))


def test_css_examples_use_complete_colors():
    """Tailwind v4 uses `var(--primary)` as the color, so bare HSL numbers are invalid."""
    css = _blocks("css")

    assert re.findall(r"--[\w-]+:\s*[\d.]+ [\d.]+% [\d.]+%", css) == []
    assert "hsl(var(" not in css
    assert "--primary: hsl(262.1 83.3% 57.8%);" in css


def test_css_examples_map_variables_the_tailwind_v4_way():
    css = _blocks("css")

    assert "@theme inline {" in css
    assert "--color-primary: var(--primary);" in css


def test_tailwind_v3_config_keeps_its_hsl_wrapper():
    """Tailwind v3 projects hold bare numbers, so their config still adds `hsl()`."""
    assert 'DEFAULT: "hsl(var(--primary))"' in _blocks("ts")
