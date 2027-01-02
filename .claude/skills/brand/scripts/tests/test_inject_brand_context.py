"""Regression tests for inject-brand-context.cjs table extraction.

The previous cell-pair regex scanned overlapping `| cell | cell |` matches,
so a `### Prohibited Terms` table with `| Term | Reason |` produced header
words and reason columns as prohibited terms while omitting every other
prohibited term. The same bug affected `### Visual Don'ts`.
"""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
SCRIPT = SCRIPTS / "inject-brand-context.cjs"
STARTER = SCRIPTS.parent / "templates" / "brand-guidelines-starter.md"


def _extract(tmp_path: Path, content: str) -> dict:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    guidelines = tmp_path / "guidelines.md"
    guidelines.write_text(content, encoding="utf-8")
    result = subprocess.run(
        [node, str(SCRIPT), "--json", str(guidelines)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_prohibited_table_skips_header_and_reason_column(tmp_path):
    context = _extract(
        tmp_path,
        "### Prohibited Terms\n\n"
        "| Term | Reason |\n"
        "|------|--------|\n"
        "| Revolutionary | Overused |\n"
        "| Synergy | Jargon |\n",
    )
    assert context["voice"]["prohibited"] == ["Revolutionary", "Synergy"]


def test_starter_prohibited_and_visual_donts_tables(tmp_path):
    context = _extract(tmp_path, STARTER.read_text(encoding="utf-8"))
    prohibited = context["voice"]["prohibited"]
    assert "Revolutionary" in prohibited
    assert "Synergy" in prohibited
    assert "Avoid" not in prohibited
    assert "Reason" not in prohibited

    donts = context["imageStyle"]["donts"]
    assert "{Item to avoid}" in donts
    assert "Avoid" not in donts
    assert "Reason" not in donts
    assert "{Why to avoid it}" not in donts


def test_visual_donts_uses_only_first_column(tmp_path):
    context = _extract(
        tmp_path,
        "### Visual Don'ts\n\n"
        "| Avoid | Why |\n"
        "|-------|-----|\n"
        "| Neon gradients | Too loud |\n"
        "| Stock clipart | Generic |\n",
    )
    assert context["imageStyle"]["donts"] == ["Neon gradients", "Stock clipart"]
