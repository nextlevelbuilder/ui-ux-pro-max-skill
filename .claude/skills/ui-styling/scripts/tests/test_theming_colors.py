"""The theming page must show colors that work in projects made by `shadcn init`."""

import colorsys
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


def _luminance(hsl):
    h, s, l = (float(part.rstrip("%")) for part in hsl.split())
    rgb = colorsys.hls_to_rgb(h / 360, l / 100, s / 100)
    red, green, blue = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def test_dark_destructive_color_is_readable():
    """Current shadcn components use it as text, older ones as a background."""
    dark = _blocks("css").split(".dark {", 1)[1]
    destructive = _luminance(re.search(r"--destructive: hsl\((.*?)\);", dark).group(1))

    for name in ("background", "destructive-foreground"):
        other = _luminance(re.search(rf"--{name}: hsl\((.*?)\);", dark).group(1))
        assert (destructive + 0.05) / (other + 0.05) >= 4.5, name


def test_css_examples_map_variables_the_tailwind_v4_way():
    css = _blocks("css")

    assert "@theme inline {" in css
    assert "--color-primary: var(--primary);" in css


def test_tailwind_v3_config_keeps_its_hsl_wrapper():
    """Tailwind v3 projects hold bare numbers, so their config still adds `hsl()`."""
    assert 'DEFAULT: "hsl(var(--primary))"' in _blocks("ts")
