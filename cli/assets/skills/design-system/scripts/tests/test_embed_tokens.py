"""The slide embedder must keep the generator's dark overrides scoped."""

import subprocess
from pathlib import Path

import pytest


SCRIPTS = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("flags", [[], ["--minimal", "--style"]])
def test_embed_starter_themes(tmp_path, flags):
    css = tmp_path / "assets/design-tokens.css"
    config = SCRIPTS.parent / "templates/design-tokens-starter.json"
    subprocess.run(
        ["node", str(SCRIPTS / "generate-tokens.cjs"), "--config", str(config), "-o", str(css)],
        check=True,
    )
    output = subprocess.check_output(
        ["node", str(SCRIPTS / "embed-tokens.cjs"), *flags], cwd=tmp_path, encoding="utf-8"
    )

    if "--style" in flags:
        assert output.startswith("<style>") and output.rstrip().endswith("</style>")
    root, separator, dark = output.partition(".dark {")
    assert separator
    assert "--card-bg: #FFFFFF;" in root
    assert "--card-bg: #111827;" not in root
    assert "--card-bg: #111827;" in dark
    assert "--color-foreground: #F9FAFB;" in dark
    if "--minimal" in flags:
        assert "--input-bg:" not in output
    else:
        assert "--input-bg: #030712;" in dark


def test_component_selector_does_not_create_a_theme(tmp_path):
    css = tmp_path / "assets/design-tokens.css"
    css.parent.mkdir()
    css.write_text(":root { --card-bg: white; } .panel.dark { --card-bg: black; }", encoding="utf-8")
    output = subprocess.check_output(
        ["node", str(SCRIPTS / "embed-tokens.cjs")], cwd=tmp_path, encoding="utf-8"
    )
    assert "--card-bg: white;" in output
    assert ".dark" not in output
    assert "black" not in output
