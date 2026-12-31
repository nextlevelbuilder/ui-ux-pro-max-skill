"""CIP presentation default filename must stay inside the mockups directory."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "cip" / "render-html.py"


def _render(images, brand):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--brand", brand, "--images", str(images)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def test_default_filename_sanitizes_traversal_and_reserved_characters(tmp_path):
    images = tmp_path / "mockups"
    images.mkdir()
    (images / "demo-business-card-20260101_120000.png").write_bytes(b"card")

    result = _render(images, "../../pwn")

    assert result.returncode == 0, result.stdout + result.stderr
    expected = images / "pwn-cip-presentation.html"
    assert expected.exists(), sorted(path.name for path in tmp_path.rglob("*.html"))
    assert list(tmp_path.rglob("*.html")) == [expected]
    assert not (tmp_path / "pwn-cip-presentation.html").exists()


def test_default_filename_collapses_separators_and_whitespace(tmp_path):
    images = tmp_path / "mockups"
    images.mkdir()
    (images / "demo-business-card-20260101_120000.png").write_bytes(b"card")

    result = _render(images, "Acme / Brand: Co")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (images / "acme-brand-co-cip-presentation.html").exists()
    assert "Acme / Brand: Co" in (images / "acme-brand-co-cip-presentation.html").read_text(
        encoding="utf-8"
    )


def test_default_filename_falls_back_for_empty_brand(tmp_path):
    images = tmp_path / "mockups"
    images.mkdir()
    (images / "demo-business-card-20260101_120000.png").write_bytes(b"card")

    result = _render(images, "   ...   ")

    assert result.returncode == 0, result.stdout + result.stderr
    assert (images / "brand-cip-presentation.html").exists()
