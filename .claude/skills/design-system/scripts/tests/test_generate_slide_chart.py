"""generate-slide.py must not crash on ordinary chart values."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "generate-slide.py"


def _load():
    spec = importlib.util.spec_from_file_location("generate_slide", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _heights(html):
    return [int(part.split("%", 1)[0]) for part in html.split('style="height: ')[1:]]


def test_chart_accepts_fractional_and_percent_strings():
    module = _load()
    html = module.generate_chart_slide({
        "bars": [
            {"label": "Q1", "value": "62.5"},
            {"label": "Q2", "value": "80%"},
            {"label": "Q3", "value": 41.7},
            {"label": "Q4", "value": 100},
        ]
    })
    assert _heights(html) == [62, 80, 41, 100]


def test_chart_draws_an_empty_bar_for_a_non_numeric_value():
    module = _load()
    html = module.generate_chart_slide({
        "bars": [{"label": "Q1", "value": "n/a"}, {"label": "Q2", "value": None}]
    })
    assert _heights(html) == [0, 0]


def test_chart_default_label_has_a_single_percent_sign():
    module = _load()
    html = module.generate_chart_slide({
        "bars": [{"label": "Q1", "value": "80%"}, {"label": "Q2", "value": 40}]
    })
    assert '<span class="bar-value">80%</span>' in html
    assert '<span class="bar-value">40%</span>' in html
