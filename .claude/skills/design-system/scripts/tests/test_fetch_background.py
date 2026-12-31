"""Regression tests for background overlay CSS and DTCG token resolution."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "fetch-background.py"
_spec = importlib.util.spec_from_file_location("fetch_background", SCRIPT)
fetch_background = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fetch_background)


def test_resolve_token_reference_follows_chained_aliases():
    tokens = {
        "primitive": {"color": {"ocean": {"500": {"$value": "#2563EB"}}}},
        "semantic": {
            "color": {
                "primary": {"$value": "{semantic.color.brand}"},
                "brand": {"$value": "{primitive.color.ocean.500}"},
            }
        },
    }
    assert fetch_background.resolve_token_reference(
        "{semantic.color.primary}", tokens
    ) == "#2563EB"


def test_resolve_token_reference_stops_on_cycles():
    tokens = {
        "semantic": {
            "color": {
                "a": {"$value": "{semantic.color.b}"},
                "b": {"$value": "{semantic.color.a}"},
            }
        }
    }
    assert fetch_background.resolve_token_reference(
        "{semantic.color.a}", tokens
    ) is None


def test_get_overlay_css_handles_non_hex_and_unresolved_colors():
    # A chained semantic reference that resolves to a 3-digit hex or an rgb()
    # value, plus a dangling reference, must never produce invalid CSS like
    # `#FFFCC` or `{primitive.color...}CC`.
    overlay = fetch_background.get_overlay_css(
        "gradient-brand",
        {
            "primary": "#FFF",
            "secondary": "rgb(16, 185, 129)",
            "accent": "{primitive.color.accent.500}",
            "background": "{primitive.color.dark.800}",
        },
    )
    assert "{primitive." not in overlay
    assert "#FFFCC" not in overlay
    assert "#3B82F6CC" in overlay  # primary fallback
    assert "rgba(16, 185, 129, 0.600)" in overlay  # secondary alpha scaled
    accent_overlay = fetch_background.get_overlay_css(
        "gradient-accent", {"accent": "{primitive.color.accent.500}"}
    )
    assert accent_overlay == "linear-gradient(135deg, #10B98199, transparent)"


def test_get_overlay_css_accepts_valid_six_digit_hex():
    overlay = fetch_background.get_overlay_css(
        "gradient-dark",
        {
            "primary": "#2563eb",
            "secondary": "#f59e0b",
            "accent": "#10b981",
            "background": "#0d0d0d",
        },
    )
    assert overlay == "linear-gradient(135deg, #0D0D0DE6, #0D0D0DB3)"


def test_get_background_image_resolves_tokens_from_file(tmp_path, monkeypatch):
    tokens = {
        "primitive": {"color": {"ocean": {"500": {"$value": "#2563EB"}}}},
        "semantic": {
            "color": {
                "primary": {"$value": "{primitive.color.ocean.500}"},
                "secondary": {"$value": "{primitive.color.ocean.500}"},
                "accent": {"$value": "{primitive.color.ocean.500}"},
                "background": {"$value": "{primitive.color.ocean.500}"},
            }
        },
    }
    tokens_path = tmp_path / "design-tokens.json"
    tokens_path.write_text(json.dumps(tokens), encoding="utf-8")
    monkeypatch.setattr(fetch_background, "TOKENS_PATH", tokens_path)

    result = fetch_background.get_background_image("hero")
    assert "{primitive." not in result["overlay"]
    assert "#2563EBE6" in result["overlay"]
