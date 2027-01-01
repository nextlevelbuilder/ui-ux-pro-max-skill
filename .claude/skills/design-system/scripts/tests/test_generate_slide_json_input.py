"""Offline regression tests for --json error handling in generate-slide.py."""

import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "generate-slide.py"


def _run(spec, output):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--json", str(spec), "--output", str(output)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def test_malformed_json_exits_2_without_traceback(tmp_path):
    spec = tmp_path / "bad.json"
    spec.write_text("{bad", encoding="utf-8")
    result = _run(spec, tmp_path / "out.html")
    assert result.returncode == 2
    assert "Error reading slide JSON" in result.stderr
    assert "Traceback" not in result.stderr
    assert not (tmp_path / "out.html").exists()


def test_missing_file_exits_2_without_traceback(tmp_path):
    result = _run(tmp_path / "missing.json", tmp_path / "out.html")
    assert result.returncode == 2
    assert "Error reading slide JSON" in result.stderr
    assert "Traceback" not in result.stderr


def test_non_object_root_exits_2_without_traceback(tmp_path):
    spec = tmp_path / "list.json"
    spec.write_text("[]", encoding="utf-8")
    result = _run(spec, tmp_path / "out.html")
    assert result.returncode == 2
    assert "root must be an object" in result.stderr
    assert "Traceback" not in result.stderr


def test_non_list_slides_exits_2_without_traceback(tmp_path):
    spec = tmp_path / "slides.json"
    spec.write_text(json.dumps({"slides": {"type": "title"}}), encoding="utf-8")
    result = _run(spec, tmp_path / "out.html")
    assert result.returncode == 2
    assert "'slides' must be an array" in result.stderr
    assert "Traceback" not in result.stderr


def test_valid_object_root_still_generates_deck(tmp_path):
    spec = tmp_path / "ok.json"
    spec.write_text(json.dumps({"title": "Demo", "slides": [{"type": "title"}]}),
                    encoding="utf-8")
    out = tmp_path / "out.html"
    result = _run(spec, out)
    assert result.returncode == 0, result.stderr
    assert out.exists()
