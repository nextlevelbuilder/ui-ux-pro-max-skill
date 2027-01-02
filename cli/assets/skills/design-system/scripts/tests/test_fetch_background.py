"""fetch-background.py must build its overlay from resolved brand colors."""

import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "fetch-background.py"


def _overlay(tmp_path, semantic_colors):
    tokens = {
        "primitive": {
            "color": {
                "ocean": {"500": {"$value": "#0EA5E9"}},
                "amber": {"500": {"$value": "#F59E0B"}},
            }
        },
        "semantic": {"color": {name: {"$value": value} for name, value in semantic_colors.items()}},
    }
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "design-tokens.json").write_text(json.dumps(tokens), encoding="utf-8")
    # "vision" uses the gradient-brand overlay: primary to secondary.
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "vision", "--json"],
        capture_output=True,
        cwd=tmp_path,
        encoding="utf-8",
        env={**os.environ, "DESIGN_SYSTEM_PROJECT_ROOT": str(tmp_path)},
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)["overlay"]


def test_overlay_follows_a_reference_to_another_semantic_token(tmp_path):
    overlay = _overlay(
        tmp_path,
        {
            "brand": "{primitive.color.ocean.500}",
            "primary": "{semantic.color.brand}",
            "secondary": "{semantic.color.highlight}",
            "highlight": "{semantic.color.warm}",
            "warm": "{primitive.color.amber.500}",
        },
    )

    assert overlay == "linear-gradient(135deg, #0EA5E9CC, #F59E0B99)"


def test_overlay_resolves_direct_references_and_literals(tmp_path):
    overlay = _overlay(
        tmp_path, {"primary": "{primitive.color.ocean.500}", "secondary": "#F59E0B"}
    )

    assert overlay == "linear-gradient(135deg, #0EA5E9CC, #F59E0B99)"
