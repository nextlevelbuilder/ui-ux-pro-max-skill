"""generate-slide.py must clamp bar heights and tolerate malformed JSON fields."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "generate-slide.py"


def _load():
    spec = importlib.util.spec_from_file_location("generate_slide_robustness", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _heights(html):
    return [int(part.split("%", 1)[0]) for part in html.split('style="height: ')[1:]]


def test_bar_height_is_clamped_to_valid_css_percentage():
    module = _load()
    assert module._bar_height(120) == 100
    assert module._bar_height("150%") == 100
    assert module._bar_height(-30) == 0
    assert module._bar_height("-5%") == 0
    assert module._bar_height("nan") == 0
    assert module._bar_height("inf") == 0
    assert module._bar_height(42.9) == 42

    html = module.generate_chart_slide({"bars": [
        {"label": "Q1", "value": -20},
        {"label": "Q2", "value": 250},
        {"label": "Q3", "value": 75},
    ]})
    assert _heights(html) == [0, 100, 75]


def test_chart_and_metrics_ignore_malformed_entries():
    module = _load()
    chart = module.generate_chart_slide({
        "bars": ["not-a-dict", None, {"label": "Q1", "value": 60}, 42]
    })
    assert _heights(chart) == [60]
    assert '<span class="bar-label">Q1</span>' in chart

    metrics = module.generate_metrics_slide({
        "metrics": "not-a-list",
    })
    assert 'class="card metric"' not in metrics

    metrics = module.generate_metrics_slide({
        "metrics": ["bad", {"value": "10K+", "label": "Active Users"}, None],
    })
    assert metrics.count('class="card metric"') == 1
    assert "10K+" in metrics


def test_generate_deck_ignores_non_object_slides():
    module = _load()
    html = module.generate_deck(["not-a-dict", None, {"type": "title", "title": "Hello"}])
    assert "Hello" in html
