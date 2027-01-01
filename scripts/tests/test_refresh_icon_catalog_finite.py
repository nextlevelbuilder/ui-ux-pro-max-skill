"""Regression tests for finite version fields in refresh-icon-catalog.py."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "refresh-icon-catalog.py"

spec = importlib.util.spec_from_file_location("refresh_icon_catalog", SCRIPT)
ric = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ric)


def _icon(**overrides):
    icon = {
        "name": "house",
        "pascal_name": "House",
        "codepoint": 100,
        "categories": ["Arrows"],
        "figma_category": "Arrows",
        "tags": ["home"],
        "published_in": 1.0,
        "updated_in": 2.0,
    }
    icon.update(overrides)
    return icon


@pytest.mark.parametrize("constant", ["NaN", "Infinity", "-Infinity"])
def test_read_json_rejects_non_rfc_constants(constant, tmp_path):
    path = tmp_path / "icons.json"
    path.write_text(f'{{"value": {constant}}}', encoding="utf-8")
    with pytest.raises(ValueError, match="non-RFC JSON numeric constant"):
        ric.read_json(path)


@pytest.mark.parametrize("field, constant", [
    ("published_in", "NaN"),
    ("published_in", "Infinity"),
    ("updated_in", "NaN"),
    ("updated_in", "-Infinity"),
])
def test_normalize_catalog_rejects_non_finite_versions(field, constant, tmp_path):
    payload = [_icon()]
    payload[0][field] = float(constant)
    with pytest.raises(ValueError, match=f"invalid {field}"):
        ric.normalize_catalog(payload, 1)


def test_normalize_catalog_keeps_finite_versions():
    [icon] = ric.normalize_catalog([_icon()], 1)
    assert icon["publishedIn"] == 1.0
    assert icon["updatedIn"] == 2.0
