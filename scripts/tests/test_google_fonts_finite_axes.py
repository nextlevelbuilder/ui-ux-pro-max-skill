"""Google Fonts refresh validation must reject non-finite axis bounds and JSON constants."""

import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "refresh-google-fonts.py"
spec = importlib.util.spec_from_file_location("refresh_google_fonts", SCRIPT)
refresher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(refresher)


def _api_payload(axes):
    return {
        "kind": "webfonts#webfontList",
        "items": [{
            "family": "Test Sans", "variants": ["regular"], "subsets": ["latin"],
            "version": "v1", "lastModified": "2026-01-01",
            "files": {"regular": "https://fonts.gstatic.com/a.woff2"},
            "category": "sans-serif", "kind": "webfonts#webfont",
            "axes": axes,
        }],
    }


@pytest.mark.parametrize("start, end", [
    (-float("inf"), float("inf")),
    (float("nan"), 900),
    (100, float("inf")),
    (-float("inf"), 900),
])
def test_validate_api_rejects_non_finite_axes(start, end):
    with pytest.raises(ValueError, match="invalid axes"):
        refresher.validate_api(_api_payload([{"tag": "wght", "start": start, "end": end}]), 1)


def test_validate_api_accepts_finite_axes():
    axes = [{"tag": "wght", "start": 100, "end": 900}]
    assert refresher.validate_api(_api_payload(axes), 1)[0]["axes"] == axes


@pytest.mark.parametrize("constant", ["Infinity", "-Infinity", "NaN"])
def test_read_json_rejects_non_rfc_numeric_constants(tmp_path, constant):
    path = tmp_path / "api.json"
    path.write_text(
        '{"kind": "webfonts#webfontList", "items": [{"axes": [{"start": '
        + constant + '}]}]}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="non-RFC JSON numeric constant"):
        refresher.read_json(path)


def test_read_json_accepts_valid_json(tmp_path):
    path = tmp_path / "valid.json"
    payload = {"kind": "webfonts#webfontList", "items": []}
    path.write_text(json.dumps(payload), encoding="utf-8")
    assert refresher.read_json(path) == payload
