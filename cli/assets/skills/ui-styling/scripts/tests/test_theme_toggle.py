"""The dark mode steps for Next.js must build and switch the theme when copied."""

import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "references" / "shadcn-theming.md"


def _block(marker):
    blocks = re.findall(r"^```tsx\n(.*?)^```", PAGE.read_text(encoding="utf-8"), re.M | re.S)
    (block,) = [block for block in blocks if marker in block]
    return block


def test_theme_toggle_is_a_client_component():
    """`useTheme` cannot run in a server component, the App Router default."""
    assert _block("function ThemeToggle").startswith('"use client"\n')


def test_theme_toggle_decides_by_the_visible_theme():
    """`theme` is "system" until the first choice; `resolvedTheme` is what the visitor sees."""
    toggle = _block("function ThemeToggle")

    assert "{ resolvedTheme, setTheme } = useTheme()" in toggle
    assert 'setTheme(resolvedTheme === "dark" ? "light" : "dark")' in toggle


def test_root_layout_types_children():
    """A new shadcn project is strict, so untyped `children` fail `next build`."""
    assert "RootLayout({ children }: { children: React.ReactNode })" in _block("function RootLayout")


def test_root_layout_stays_a_server_component():
    layout = _block("function RootLayout")

    assert '"use client"' not in layout
    assert 'defaultTheme="system"' in layout
