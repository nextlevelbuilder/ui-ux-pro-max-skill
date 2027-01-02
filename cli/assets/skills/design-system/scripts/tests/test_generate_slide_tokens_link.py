"""The stylesheet link in a generated deck must resolve from where the deck is saved."""

import json
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
SCRIPT = SCRIPTS / "generate-slide.py"
# generate-slide.py looks for the tokens in <project>/assets/design-tokens.css
TOKENS_CSS = SCRIPTS.parents[3] / "assets" / "design-tokens.css"


@pytest.fixture(autouse=True)
def _project_is_this_checkout(monkeypatch):
    monkeypatch.setenv("DESIGN_SYSTEM_PROJECT_ROOT", str(SCRIPTS.parents[3]))


def _href(html):
    marker = '<link rel="stylesheet" href="'
    start = html.index(marker, html.index("SINGLE SOURCE OF TRUTH")) + len(marker)
    return html[start:html.index('"', start)]


def test_link_resolves_from_a_custom_output_folder(tmp_path):
    spec = tmp_path / "deck.json"
    spec.write_text(json.dumps({"title": "T", "slides": [{"type": "title"}]}), encoding="utf-8")
    out = tmp_path / "exports" / "q4" / "deck.html"

    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--json", str(spec), "--output", str(out)],
        capture_output=True, encoding="utf-8", errors="replace",
    )

    assert result.returncode == 0, result.stderr
    href = _href(out.read_text(encoding="utf-8"))
    assert (out.parent / unquote(urlsplit(href).path)).resolve() == TOKENS_CSS.resolve(), href


def test_link_escapes_special_characters_in_folder_names():
    import importlib.util

    spec = importlib.util.spec_from_file_location("generate_slide", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.TOKENS_CSS = SCRIPTS / "C# 100%" / "design-tokens.css"

    assert module.tokens_css_href(SCRIPTS / "deck.html") == "C%23%20100%25/design-tokens.css"


def test_default_location_keeps_the_existing_link():
    import importlib.util

    spec = importlib.util.spec_from_file_location("generate_slide", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    assert module.tokens_css_href() == "../../../assets/design-tokens.css"
    default_dir = module.OUTPUT_DIR
    assert (default_dir / module.tokens_css_href(default_dir / "demo.html")).resolve() == TOKENS_CSS.resolve()
