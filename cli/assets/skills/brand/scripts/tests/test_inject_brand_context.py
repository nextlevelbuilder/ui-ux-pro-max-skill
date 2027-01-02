"""Regression tests for inject-brand-context.cjs.

extractVoice() parsed the Prohibited Terms table with a global regex that
consumed the pipe shared by two columns, so matches alternated between the
Avoid column and the Reason column. Against the bundled starter template this
returned ["Revolutionary", "Vague claim", "Seamless", "Corporate jargon",
"Leverage"]: two banned terms were never enforced and two pieces of reason
prose were injected as if they were banned vocabulary.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
SCRIPT = SCRIPTS / "inject-brand-context.cjs"
BRAND_STARTER = SCRIPTS.parent / "templates" / "brand-guidelines-starter.md"


def _run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    return subprocess.run(
        [node, str(SCRIPT), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_bundled_starter_template_prohibited_terms(tmp_path):
    result = _run("--json", str(BRAND_STARTER), cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    voice = json.loads(result.stdout)["voice"]
    assert voice["prohibited"] == [
        "Revolutionary",
        "Best-in-class",
        "Seamless",
        "Synergy",
        "Leverage",
    ]
    assert voice["traits"] == ["Professional", "Helpful", "Clear", "Confident"]


def test_reason_column_is_not_reported_as_prohibited(tmp_path):
    guidelines = tmp_path / "brand-guidelines.md"
    guidelines.write_text(
        "# Brand Guidelines\n\n"
        "### Prohibited Terms\n\n"
        "| Avoid | Reason |\n"
        "|-------|--------|\n"
        "| Synergy | Corporate jargon |\n"
        "| Leverage | Use \"use\" instead |\n"
        "| Disrupt | Overused |\n",
        encoding="utf-8",
    )

    result = _run("--json", str(guidelines), cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["voice"]["prohibited"] == [
        "Synergy",
        "Leverage",
        "Disrupt",
    ]


@pytest.mark.parametrize("separator", ["| :--- | ---: |", "| :---: | :---: |", "|---|---|"])
def test_aligned_separator_rows_are_skipped(tmp_path, separator):
    guidelines = tmp_path / "brand-guidelines.md"
    guidelines.write_text(
        "# Brand Guidelines\n\n"
        "### Prohibited Terms\n\n"
        "| Avoid | Reason |\n"
        f"{separator}\n"
        "| **Synergy** | Corporate jargon |\n"
        "| **Best-in-class** | Vague claim |\n",
        encoding="utf-8",
    )

    result = _run("--json", str(guidelines), cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["voice"]["prohibited"] == [
        "Synergy",
        "Best-in-class",
    ]


def test_prompt_output_uses_prohibited_terms_not_reasons(tmp_path):
    result = _run(str(BRAND_STARTER), cwd=tmp_path)

    assert result.returncode == 0, result.stderr
    assert "Prohibited Terms: Revolutionary, Best-in-class, Seamless, Synergy, Leverage" in result.stdout
    assert "Corporate jargon" not in result.stdout
    assert "Vague claim" not in result.stdout
