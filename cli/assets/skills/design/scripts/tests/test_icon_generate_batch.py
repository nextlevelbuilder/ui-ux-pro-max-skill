"""Offline regression tests for positive --batch counts in icon/generate.py."""

import importlib.util
import sys
import types as pytypes
from pathlib import Path
from unittest import mock

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "icon" / "generate.py"


class _Config:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


@pytest.fixture
def gen(monkeypatch):
    google = pytypes.ModuleType("google")
    genai = pytypes.ModuleType("google.genai")
    types = pytypes.ModuleType("google.genai.types")
    types.GenerateContentConfig = _Config
    genai.Client = mock.MagicMock()
    genai.types = types
    google.genai = genai
    monkeypatch.setitem(sys.modules, "google", google)
    monkeypatch.setitem(sys.modules, "google.genai", genai)
    monkeypatch.setitem(sys.modules, "google.genai.types", types)
    spec = importlib.util.spec_from_file_location("icon_generate_batch_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.GEMINI_API_KEY = "test-key"
    return mod


def _run_main(gen, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["generate.py", *args])
    gen.main()


@pytest.mark.parametrize("value", ["0", "-2", "-1", "abc", "1.5"])
def test_main_rejects_non_positive_batch(gen, monkeypatch, capsys, value):
    with pytest.raises(SystemExit) as raised:
        _run_main(gen, monkeypatch, "--prompt", "crane", "--batch", value)
    assert raised.value.code == 2
    assert "batch count must be" in capsys.readouterr().err
    assert gen.genai.Client.return_value.models.generate_content.call_count == 0


def test_generate_batch_rejects_non_positive_count(gen):
    assert gen.generate_batch("crane", 0, "/tmp/icons") == []
    assert gen.generate_batch("crane", -3, "/tmp/icons") == []
    assert gen.generate_batch("crane", True, "/tmp/icons") == []
    assert gen.genai.Client.return_value.models.generate_content.call_count == 0


def test_main_accepts_positive_batch(gen, monkeypatch, tmp_path):
    client = gen.genai.Client.return_value
    svg = '<svg viewBox="0 0 24 24"><path d="M0 0"/></svg>'
    cand = mock.Mock()
    cand.text = f"{svg}\n{svg}"
    resp = mock.Mock()
    resp.candidates = [cand]
    resp.text = cand.text
    resp.candidates[0].finish_reason = None
    client.models.generate_content.return_value = resp

    _run_main(gen, monkeypatch, "--prompt", "crane", "--batch", "2",
              "--output-dir", str(tmp_path))
    assert len(list(tmp_path.glob("crane_*.svg"))) == 2
