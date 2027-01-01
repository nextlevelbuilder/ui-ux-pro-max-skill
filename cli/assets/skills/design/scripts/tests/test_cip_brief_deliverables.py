"""Regression tests for deduplicating recommended deliverables in get_cip_brief."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
SEARCH_SCRIPT = SCRIPTS / "cip" / "search.py"


@pytest.fixture(scope="module")
def cip_core():
    spec = importlib.util.spec_from_file_location("cip_core_brief_under_test", SCRIPTS / "cip" / "core.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "industry_query",
    ["real estate", "fashion", "retail", "automotive", "manufacturing"],
)
def test_get_cip_brief_deduplicates_recommended_deliverables(cip_core, industry_query):
    brief = cip_core.get_cip_brief("Acme", industry_query)
    names = [item["Deliverable"] for item in brief["recommended_deliverables"]]
    assert names, f"Expected at least one deliverable for {industry_query}"
    assert len(names) == len(set(names)), f"Duplicate deliverables returned for {industry_query}: {names}"


def test_every_industry_in_catalog_has_unique_recommended_deliverables(cip_core):
    rows = cip_core._load_csv(cip_core.DATA_DIR / "industries.csv")
    assert rows
    for row in rows:
        brief = cip_core.get_cip_brief("Acme", row["Industry"])
        names = [item["Deliverable"] for item in brief["recommended_deliverables"]]
        assert len(names) <= 5
        assert len(names) == len(set(names)), f"{row['Industry']} returned duplicates: {names}"


def test_get_cip_brief_continues_past_duplicates_and_misses_up_to_five(cip_core, monkeypatch):
    fake_industry = {
        "Industry": "Custom",
        "CIP Style": "Modern Tech",
        "Key Deliverables": "alpha dup miss beta gamma delta epsilon zeta",
    }
    lookup = {
        "alpha": {"Deliverable": "Card"},
        "dup": {"Deliverable": "Card"},
        "miss": None,
        "beta": {"Deliverable": "Envelope"},
        "gamma": {"Deliverable": "Folder"},
        "delta": {"Deliverable": "Badge"},
        "epsilon": {"Deliverable": "Signage"},
        "zeta": {"Deliverable": "Notebook"},
    }

    def fake_search(query, domain=None, max_results=3):
        if domain == "industry":
            return {"results": [fake_industry]}
        if domain == "style":
            return {"results": [{"Style Name": "Modern Tech"}]}
        if domain == "deliverable":
            hit = lookup.get(query)
            return {"results": [hit] if hit else []}
        return {"results": []}

    monkeypatch.setattr(cip_core, "search", fake_search)
    brief = cip_core.get_cip_brief("Acme", "custom")
    assert [item["Deliverable"] for item in brief["recommended_deliverables"]] == [
        "Card",
        "Envelope",
        "Folder",
        "Badge",
        "Signage",
    ]


def test_cip_search_cli_brief_json_has_no_duplicate_deliverables():
    proc = subprocess.run(
        [sys.executable, str(SEARCH_SCRIPT), "fashion", "--cip-brief", "-b", "Acme", "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert proc.returncode == 0, proc.stderr
    brief = json.loads(proc.stdout)
    names = [item["Deliverable"] for item in brief["recommended_deliverables"]]
    assert names
    assert len(names) == len(set(names))
