"""Result limits and slide positions must be positive across the design search CLIs."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SKILLS_DIR = Path(__file__).resolve().parents[3]

CLI_CASES = [
    (SKILLS_DIR / "design-system/scripts/search-slides.py", ["problem slide", "-n"]),
    (SKILLS_DIR / "design/scripts/logo/search.py", ["minimal", "-n"]),
    (SKILLS_DIR / "design/scripts/cip/search.py", ["business card", "-m"]),
]

CORE_CASES = [
    (SKILLS_DIR / "design-system/scripts/slide_search_core.py", "strategy", "problem slide"),
    (SKILLS_DIR / "design/scripts/logo/core.py", "style", "minimal"),
    (SKILLS_DIR / "design/scripts/cip/core.py", "deliverable", "business card"),
]


@pytest.mark.parametrize("script, prefix", CLI_CASES, ids=lambda p: p.name if isinstance(p, Path) else None)
@pytest.mark.parametrize("limit", ["0", "-1", "-10", "abc"])
def test_cli_rejects_non_positive_or_non_numeric_result_limit(script, prefix, limit):
    proc = subprocess.run(
        [sys.executable, str(script), *prefix, limit],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "positive integer" in proc.stderr


@pytest.mark.parametrize("option", ["--position", "--total"])
@pytest.mark.parametrize("value", ["0", "-1"])
def test_slide_context_rejects_non_positive_position_or_total(option, value):
    script = SKILLS_DIR / "design-system/scripts/search-slides.py"
    proc = subprocess.run(
        [sys.executable, str(script), "problem slide", "--context", option, value],
        capture_output=True,
        text=True,
    )
    assert proc.returncode != 0
    assert "positive integer" in proc.stderr


def _load_core(path):
    spec = importlib.util.spec_from_file_location(f"positive_limits_{path.parent.parent.name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("core_path, domain, query", CORE_CASES, ids=lambda p: p.name if isinstance(p, Path) else None)
@pytest.mark.parametrize("limit", [0, -1, -5])
def test_core_search_does_not_slice_from_tail_for_non_positive_limit(core_path, domain, query, limit):
    core = _load_core(core_path)
    config = core.CSV_CONFIG[domain]
    filepath = core.DATA_DIR / config["file"]
    assert core._search_csv(filepath, config["search_cols"], config["output_cols"], query, limit) == []
    positive = core._search_csv(filepath, config["search_cols"], config["output_cols"], query, 3)
    assert positive
