"""cip/render-html.py must show every mockup type cip/generate.py saves, not only PNG."""

import base64
import re
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "cip" / "render-html.py"


def _render(images, output):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--brand", "Demo", "--images", str(images), "--output", str(output)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )


def _shown(output):
    """MIME type, bytes and title of each mockup in the presentation, in page order."""
    html = output.read_text(encoding="utf-8")
    return [
        (mime_type, base64.b64decode(data), title)
        for mime_type, data, title in re.findall(r'<img src="data:([^;"]+);base64,([^"]+)" alt="([^"]+)"', html)
    ]


def test_folder_of_jpeg_mockups_is_rendered(tmp_path):
    # The Pro model returns JPEG, so generate.py --model pro leaves only .jpg files.
    (tmp_path / "demo-business-card-20260101_120000.jpg").write_bytes(b"card")
    (tmp_path / "demo-polo-shirt-20260101_120010.jpg").write_bytes(b"shirt")
    output = tmp_path / "out.html"

    result = _render(tmp_path, output)

    assert output.exists(), result.stdout + result.stderr
    assert _shown(output) == [
        ("image/jpeg", b"card", "Business Card"),
        ("image/jpeg", b"shirt", "Polo Shirt"),
    ]


def test_mixed_folder_shows_every_mockup_and_skips_other_files(tmp_path):
    (tmp_path / "demo-business-card-20260101_120000.png").write_bytes(b"png")
    (tmp_path / "demo-envelope-20260101_120010.webp").write_bytes(b"webp")
    (tmp_path / "demo-folder-20260101_120020.jpeg").write_bytes(b"jpeg")
    (tmp_path / "demo-polo-shirt-20260101_120030.JPG").write_bytes(b"upper-case")
    (tmp_path / "demo-notes.txt").write_bytes(b"not a mockup")
    output = tmp_path / "out.html"

    result = _render(tmp_path, output)

    assert output.exists(), result.stdout + result.stderr
    assert _shown(output) == [
        ("image/png", b"png", "Business Card"),
        ("image/webp", b"webp", "Envelope"),
        ("image/jpeg", b"jpeg", "Presentation Folder"),
        ("image/jpeg", b"upper-case", "Polo Shirt"),
    ]
    assert "4 Items" in output.read_text(encoding="utf-8")


def test_folder_without_images_reports_an_error(tmp_path):
    (tmp_path / "demo-notes.txt").write_bytes(b"not a mockup")
    output = tmp_path / "out.html"

    result = _render(tmp_path, output)

    assert "No PNG, JPEG or WebP images found" in result.stdout
    assert not output.exists()


def test_default_output_name_drops_characters_windows_cannot_store(tmp_path):
    (tmp_path / "demo-business-card-20260101_120000.png").write_bytes(b"png")

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--brand", "AC/DC: Why?", "--images", str(tmp_path)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )

    assert (tmp_path / "ac-dc--why--cip-presentation.html").is_file(), result.stdout + result.stderr
