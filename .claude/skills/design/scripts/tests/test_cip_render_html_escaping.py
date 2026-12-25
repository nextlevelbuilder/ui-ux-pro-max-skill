"""Brand and mockup text must be escaped in the CIP HTML presentation."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "cip" / "render-html.py"


def test_brand_and_fallback_title_are_escaped(tmp_path):
    (tmp_path / "acme-signage-&-badge-20260101_120000.png").write_bytes(b"png")
    output = tmp_path / "out.html"
    brand = 'Ben & Jerry\'s <script>alert("x")</script>'

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--brand", brand, "--industry", "food & drink",
         "--images", str(tmp_path), "--output", str(output)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )

    assert output.exists(), result.stdout + result.stderr
    html = output.read_text(encoding="utf-8")
    # The brand is text everywhere, never live markup or a broken attribute.
    assert "<script>alert" not in html
    assert "&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;" in html
    assert "Ben &amp; Jerry&#x27;s" in html
    # A deliverable with no preset entry takes its title from the filename.
    assert 'alt="Acme Signage &amp; Badge 20260101 120000"' in html
    assert "Acme Signage &amp; Badge 20260101 120000" in html
