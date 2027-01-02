#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WCAG 2.1 contrast audit and hue-preserving accessible color suggestions.

Audits the semantic foreground/background pairs of a generated design system
in both light and dark modes. Failing pairs get a deterministic replacement
hex that keeps the original hue (and as much saturation as possible) while
meeting the pair's AA threshold.

Luminance and contrast math are reused from design_system.py so preview,
token export, and this audit never drift.
"""

from design_system import (
    _contrast_ratio,
    _derive_dark_palette,
    _derive_light_palette,
    _palette_is_dark,
    _relative_luminance,
)

AA_NORMAL = 4.5
AAA_NORMAL = 7.0
AA_LARGE = 3.0

# Semantic keys produced by DesignSystemGenerator.generate() → colors.csv columns.
_SEMANTIC_TO_CSV = (
    ("primary", "Primary"),
    ("on_primary", "On Primary"),
    ("secondary", "Secondary"),
    ("on_secondary", "On Secondary"),
    ("accent", "Accent"),
    ("on_accent", "On Accent"),
    ("background", "Background"),
    ("foreground", "Foreground"),
    ("card", "Card"),
    ("card_foreground", "Card Foreground"),
    ("muted", "Muted"),
    ("muted_foreground", "Muted Foreground"),
    ("border", "Border"),
    ("destructive", "Destructive"),
    ("on_destructive", "On Destructive"),
    ("ring", "Ring"),
    ("notes", "Notes"),
)

# (label, foreground key fallbacks, background key fallbacks, target_ratio)
# Keys match DesignSystemGenerator.generate() / preview.py (legacy cta/text included).
_TEXT_PAIRS = (
    ("Text on Background", ("text", "foreground"), ("background",), AA_NORMAL),
    ("Primary on Background", ("primary",), ("background",), AA_NORMAL),
    ("CTA text on CTA", ("on_cta", "on_accent"), ("cta", "accent"), AA_NORMAL),
    ("Secondary on Background", ("secondary",), ("background",), AA_NORMAL),
)

_UI_PAIRS = (
    ("Primary vs Background", ("primary",), ("background",), AA_LARGE),
    ("CTA vs Background", ("cta", "accent"), ("background",), AA_LARGE),
    ("Border vs Background", ("border",), ("background",), AA_LARGE),
)

_BINARY_SEARCH_STEPS = 32


def _rounded_ratio(ratio):
    if ratio is None:
        return None
    return round(ratio, 2)


def _first_hex(colors, keys):
    for key in keys:
        value = (colors.get(key) or "").strip()
        if value:
            return value
    return None


def _hex_channels(hex_color):
    """Return (r, g, b) in 0–255, or None if the hex is not a 3/6-digit color."""
    if not hex_color:
        return None
    value = str(hex_color).strip().lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    if len(value) != 6:
        return None
    try:
        return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return None


def _rgb_to_hex(red, green, blue):
    ri = max(0, min(255, int(round(red * 255.0))))
    gi = max(0, min(255, int(round(green * 255.0))))
    bi = max(0, min(255, int(round(blue * 255.0))))
    return "#{:02X}{:02X}{:02X}".format(ri, gi, bi)


def hex_to_hsl(hex_color):
    """Return (h, s, l) in 0–1 for a hex color, or None if unparseable."""
    channels = _hex_channels(hex_color)
    if channels is None:
        return None
    red, green, blue = (channel / 255.0 for channel in channels)
    max_c = max(red, green, blue)
    min_c = min(red, green, blue)
    lightness = (max_c + min_c) / 2.0
    delta = max_c - min_c
    if delta == 0:
        return 0.0, 0.0, lightness
    saturation = delta / (2.0 - max_c - min_c) if lightness > 0.5 else delta / (max_c + min_c)
    if max_c == red:
        hue = ((green - blue) / delta) % 6.0
    elif max_c == green:
        hue = (blue - red) / delta + 2.0
    else:
        hue = (red - green) / delta + 4.0
    return hue / 6.0, saturation, lightness


def hsl_to_hex(hue, saturation, lightness):
    """Convert HSL (0–1 each) to an uppercase #RRGGBB hex string."""
    hue = hue % 1.0
    saturation = max(0.0, min(1.0, saturation))
    lightness = max(0.0, min(1.0, lightness))
    if saturation == 0:
        return _rgb_to_hex(lightness, lightness, lightness)

    def hue_to_channel(p, q, t):
        if t < 0:
            t += 1.0
        if t > 1:
            t -= 1.0
        if t < 1.0 / 6.0:
            return p + (q - p) * 6.0 * t
        if t < 0.5:
            return q
        if t < 2.0 / 3.0:
            return p + (q - p) * (2.0 / 3.0 - t) * 6.0
        return p

    q = lightness * (1 + saturation) if lightness < 0.5 else lightness + saturation - lightness * saturation
    p = 2.0 * lightness - q
    red = hue_to_channel(p, q, hue + 1.0 / 3.0)
    green = hue_to_channel(p, q, hue)
    blue = hue_to_channel(p, q, hue - 1.0 / 3.0)
    return _rgb_to_hex(red, green, blue)


def wcag_level(ratio):
    """Map a contrast ratio onto AAA / AA / AA Large / Fail."""
    if ratio is None:
        return "Fail"
    if ratio >= AAA_NORMAL:
        return "AAA"
    if ratio >= AA_NORMAL:
        return "AA"
    if ratio >= AA_LARGE:
        return "AA Large"
    return "Fail"


def suggest_accessible_foreground(foreground, background, target_ratio):
    """Return (hex, ratio) for a hue-preserving foreground that meets target_ratio.

    Lightness is binary-searched in HSL while hue and saturation stay fixed.
    On a light background the search darkens; on a dark background it lightens.
    If the original hue/saturation cannot reach the target even at extreme
    lightness, saturation is reduced (hue still held) and finally black or
    white is used as a last resort.
    """
    current = _contrast_ratio(foreground, background)
    if current is not None and current >= target_ratio:
        return foreground.strip(), _rounded_ratio(current)

    hsl = hex_to_hsl(foreground)
    bg_luminance = _relative_luminance(background)
    if hsl is None or bg_luminance is None:
        return None, None

    hue, saturation, lightness = hsl
    darken = not _palette_is_dark({"Background": background})

    def candidate(light_value, sat_value=saturation):
        return hsl_to_hex(hue, sat_value, light_value)

    def search_lightness(sat_value, low, high, prefer_high):
        """Binary-search lightness; prefer the bound closer to the original."""
        best_hex = None
        best_ratio = None
        lo, hi = low, high
        for _ in range(_BINARY_SEARCH_STEPS):
            mid = (lo + hi) / 2.0
            hex_val = candidate(mid, sat_value)
            ratio = _contrast_ratio(hex_val, background) or 0.0
            if ratio >= target_ratio:
                best_hex, best_ratio = hex_val, ratio
                if prefer_high:
                    lo = mid
                else:
                    hi = mid
            else:
                if prefer_high:
                    hi = mid
                else:
                    lo = mid
        return best_hex, best_ratio

    if darken:
        best_hex, best_ratio = search_lightness(saturation, 0.0, lightness, prefer_high=True)
        extreme_l = 0.0
        fallback_hex = "#000000"
    else:
        best_hex, best_ratio = search_lightness(saturation, lightness, 1.0, prefer_high=False)
        extreme_l = 1.0
        fallback_hex = "#FFFFFF"

    if best_hex is None:
        extreme = candidate(extreme_l, saturation)
        extreme_ratio = _contrast_ratio(extreme, background) or 0.0
        if extreme_ratio >= target_ratio:
            best_hex, best_ratio = extreme, extreme_ratio
        else:
            # Keep hue; drop saturation until the extreme lightness passes.
            lo_s, hi_s = 0.0, saturation
            for _ in range(_BINARY_SEARCH_STEPS):
                mid_s = (lo_s + hi_s) / 2.0
                hex_val = candidate(extreme_l, mid_s)
                ratio = _contrast_ratio(hex_val, background) or 0.0
                if ratio >= target_ratio:
                    best_hex, best_ratio = hex_val, ratio
                    lo_s = mid_s
                else:
                    hi_s = mid_s
            if best_hex is None:
                best_hex = fallback_hex
                best_ratio = _contrast_ratio(best_hex, background) or 0.0

    return best_hex, _rounded_ratio(best_ratio)


def _to_csv_palette(colors):
    palette = {}
    for semantic, csv_key in _SEMANTIC_TO_CSV:
        value = colors.get(semantic)
        if value:
            palette[csv_key] = value
    if "Accent" not in palette and colors.get("cta"):
        palette["Accent"] = colors["cta"]
    if "On Accent" not in palette and colors.get("on_cta"):
        palette["On Accent"] = colors["on_cta"]
    if "Foreground" not in palette and colors.get("text"):
        palette["Foreground"] = colors["text"]
    return palette


def _from_csv_palette(palette):
    colors = {}
    for semantic, csv_key in _SEMANTIC_TO_CSV:
        value = palette.get(csv_key)
        if value:
            colors[semantic] = value
    if "accent" in colors:
        colors.setdefault("cta", colors["accent"])
    if "on_accent" in colors:
        colors.setdefault("on_cta", colors["on_accent"])
    if "foreground" in colors:
        colors.setdefault("text", colors["foreground"])
    return colors


def _infer_mode(colors, fallback=None):
    """Classify a palette by actual background luminance.

    `color_mode` on a generated design system is product/style intent and can
    disagree with the resolved hex surfaces (fintech, crypto, and gaming
    palettes ship dark backgrounds while color_mode stays "light"). Trusting
    that field labels a dark native palette as light, marks light as already
    seen, and skips deriving a real light counterpart — so both audit modes
    end up dark.

    Luminance is the source of truth whenever the background hex is
    measurable. `fallback` (typically color_mode, or "dark"/"light" for
    explicit counterpart palettes) is only a tiebreaker when luminance
    cannot be computed. The dark/light gap in shipped data is wide, so a
    measurable surface is never ambiguous.
    """
    background = (colors or {}).get("background", "")
    if _relative_luminance(background) is None:
        return fallback if fallback in ("light", "dark") else "light"
    return "dark" if _palette_is_dark({"Background": background}) else "light"


def _collect_palettes(design_system):
    """Return [(mode, colors), ...] for the native palette and the other mode.

    Each palette is labeled by background luminance so a "light" row always
    has light surfaces. Explicit `dark_colors` / `light_colors` fill the
    matching empty slot (also classified by luminance, with the key as
    fallback when the hex is unparseable). Otherwise the missing mode is
    derived with the same helpers the generator uses, and only kept if the
    derived surfaces actually match the intended mode.
    """
    colors = dict(design_system.get("colors") or {})
    palettes = []
    seen = set()

    def add(mode, palette):
        if not palette or mode in seen:
            return
        seen.add(mode)
        palettes.append((mode, palette))

    native_mode = _infer_mode(colors, design_system.get("color_mode"))
    add(native_mode, colors)
    explicit_dark = design_system.get("dark_colors") or {}
    if explicit_dark:
        add(_infer_mode(explicit_dark, "dark"), explicit_dark)
    explicit_light = design_system.get("light_colors") or {}
    if explicit_light:
        add(_infer_mode(explicit_light, "light"), explicit_light)

    if colors:
        csv_palette = _to_csv_palette(colors)
        if "dark" not in seen:
            derived_dark = _from_csv_palette(_derive_dark_palette(csv_palette))
            if _infer_mode(derived_dark) == "dark":
                add("dark", derived_dark)
        if "light" not in seen:
            derived_light = _from_csv_palette(_derive_light_palette(csv_palette))
            if _infer_mode(derived_light) == "light":
                add("light", derived_light)
    return palettes


def _audit_pair(label, foreground, background, target_ratio, mode):
    ratio = _contrast_ratio(foreground, background)
    if ratio is None:
        return None
    rounded = _rounded_ratio(ratio)
    aa_pass = ratio >= target_ratio
    row = {
        "pair": label,
        "foreground": foreground,
        "background": background,
        "ratio": rounded,
        "target_ratio": target_ratio,
        "wcag_aa": aa_pass,
        "wcag_aaa": ratio >= AAA_NORMAL,
        "level": wcag_level(ratio),
        "mode": mode,
    }
    if not aa_pass:
        suggested, suggested_ratio = suggest_accessible_foreground(
            foreground, background, target_ratio
        )
        if suggested:
            row["suggested_foreground"] = suggested
            row["suggested_ratio"] = suggested_ratio
    return row


def _audit_palette(colors, mode):
    rows = []
    for label, fg_keys, bg_keys, target in _TEXT_PAIRS + _UI_PAIRS:
        foreground = _first_hex(colors, fg_keys)
        background = _first_hex(colors, bg_keys)
        if not foreground or not background:
            continue
        row = _audit_pair(label, foreground, background, target, mode)
        if row is not None:
            rows.append(row)
    return rows


def audit_design_system_contrast(design_system):
    """Audit every key semantic pair in light and dark palettes.

    Returns:
        {
            "summary": {
                "total", "passed", "failed", "aa_pass_rate", "all_passed"
            },
            "pairs": [...]
        }
    """
    pairs = []
    for mode, palette in _collect_palettes(design_system or {}):
        pairs.extend(_audit_palette(palette, mode))

    total = len(pairs)
    passed = sum(1 for row in pairs if row.get("wcag_aa"))
    failed = total - passed
    aa_pass_rate = round((passed / total) if total else 1.0, 4)
    return {
        "summary": {
            "total": total,
            "passed": passed,
            "failed": failed,
            "aa_pass_rate": aa_pass_rate,
            "all_passed": failed == 0,
        },
        "pairs": pairs,
    }


def format_contrast_audit_ascii(audit):
    """Human-readable terminal section appended after the ASCII design-system box."""
    summary = (audit or {}).get("summary") or {}
    pairs = (audit or {}).get("pairs") or []
    total = summary.get("total", 0)
    passed = summary.get("passed", 0)
    failed = summary.get("failed", 0)
    rate = summary.get("aa_pass_rate") or 0.0
    lines = [
        "Contrast Audit (WCAG 2.1)",
        "  {} pairs | {} passed | {} failed | AA pass rate {:.1%}".format(
            total, passed, failed, rate
        ),
        "",
    ]
    if summary.get("all_passed") and total:
        lines.append("  All audited pairs meet their WCAG AA target.")
        lines.append("")
    for row in pairs:
        status = "PASS" if row.get("wcag_aa") else "FAIL"
        ratio = row.get("ratio")
        ratio_text = "{:.2f}:1".format(ratio) if ratio is not None else "n/a"
        lines.append(
            "  [{}] {} ({})  {} on {}  {}  {} (AA {:.1f}:1)".format(
                status,
                row.get("pair", ""),
                row.get("mode", ""),
                row.get("foreground", ""),
                row.get("background", ""),
                ratio_text,
                row.get("level", "Fail"),
                row.get("target_ratio") or 0,
            )
        )
        if not row.get("wcag_aa") and row.get("suggested_foreground"):
            suggested_ratio = row.get("suggested_ratio")
            suggested_text = (
                "{:.2f}:1".format(suggested_ratio) if suggested_ratio is not None else "n/a"
            )
            lines.append(
                "         suggested {}  {}".format(
                    row["suggested_foreground"], suggested_text
                )
            )
    return "\n".join(lines).rstrip() + "\n"


def format_contrast_audit_markdown(audit):
    """Markdown table for --format markdown and MASTER.md."""
    summary = (audit or {}).get("summary") or {}
    pairs = (audit or {}).get("pairs") or []
    total = summary.get("total", 0)
    passed = summary.get("passed", 0)
    failed = summary.get("failed", 0)
    rate = summary.get("aa_pass_rate") or 0.0
    lines = [
        "## Contrast Audit (WCAG 2.1)",
        "",
        "**{} pairs · {} passed · {} failed · AA pass rate {:.1%}**".format(
            total, passed, failed, rate
        ),
        "",
    ]
    if summary.get("all_passed") and total:
        lines.append("All audited pairs meet their WCAG AA target.")
        lines.append("")
    lines.extend([
        "| Pair | Mode | Foreground | Background | Ratio | Target | Level | Suggested |",
        "|------|------|------------|------------|-------|--------|-------|-----------|",
    ])
    for row in pairs:
        ratio = row.get("ratio")
        ratio_text = "{:.2f}:1".format(ratio) if ratio is not None else "n/a"
        target = row.get("target_ratio")
        target_text = "{:.1f}:1".format(target) if target is not None else ""
        if row.get("wcag_aa"):
            suggested = "—"
        elif row.get("suggested_foreground"):
            suggested_ratio = row.get("suggested_ratio")
            suggested_text = (
                "{:.2f}:1".format(suggested_ratio) if suggested_ratio is not None else ""
            )
            suggested = "`{}` ({})".format(row["suggested_foreground"], suggested_text).strip()
        else:
            suggested = "—"
        lines.append(
            "| {} | {} | `{}` | `{}` | {} | {} | {} | {} |".format(
                row.get("pair", ""),
                row.get("mode", ""),
                row.get("foreground", ""),
                row.get("background", ""),
                ratio_text,
                target_text,
                row.get("level", "Fail"),
                suggested,
            )
        )
    lines.append("")
    return "\n".join(lines)
