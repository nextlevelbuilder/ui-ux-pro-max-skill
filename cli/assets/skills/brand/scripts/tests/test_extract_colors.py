"""Regression tests for extract-colors.cjs short hex support."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "extract-colors.cjs"


def _node(expression):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    source = (
        f"const m = require({json.dumps(str(SCRIPT))}); "
        f"console.log(JSON.stringify({expression}));"
    )
    result = subprocess.run([node, "-e", source], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_extract_hex_colors_includes_short_and_long_hex_without_splitting():
    colors = _node(
        'm.extractHexColors("#000 #111 #333 #3B82F6 #abc123 #f0a")'
    )
    assert colors == ["#000", "#111", "#333", "#3B82F6", "#abc123", "#f0a"]


@pytest.mark.parametrize("hex_color, expected", [
    ("#000", {"r": 0, "g": 0, "b": 0}),
    ("#fff", {"r": 255, "g": 255, "b": 255}),
    ("#abc", {"r": 170, "g": 187, "b": 204}),
    ("#3B82F6", {"r": 59, "g": 130, "b": 246}),
])
def test_hex_to_rgb_expands_short_hex(hex_color, expected):
    assert _node(f"m.hexToRgb({json.dumps(hex_color)})") == expected


def test_hex_to_rgb_rejects_invalid_lengths():
    assert _node('m.hexToRgb("#12345")') is None
    assert _node('m.hexToRgb("#12")') is None


def test_distance_and_compliance_work_with_short_hex():
    assert _node('m.colorDistance("#000", "#000000")') == 0
    assert _node('m.calculateCompliance(["#000", "#111"], ["#000000", "#111111"])') == 100


def test_parse_brand_colors_reads_neutral_short_hex_palette(tmp_path):
    guidelines = tmp_path / "brand-guidelines.md"
    guidelines.write_text(
        "### Neutral\n- Black: #000\n- Charcoal: #111\n- Slate: #333\n"
        "### Primary\n- Brand: #3B82F6\n",
        encoding="utf-8",
    )
    palette = _node(f"m.parseBrandColors({json.dumps(str(guidelines))})")
    assert palette["neutral"] == ["#000", "#111", "#333"]
    assert palette["primary"] == ["#3B82F6"]
    assert set(palette["all"]) == {"#000", "#111", "#333", "#3B82F6"}
