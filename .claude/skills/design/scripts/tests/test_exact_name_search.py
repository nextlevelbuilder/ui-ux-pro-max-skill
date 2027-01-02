"""cip and logo searches must find an entry by its own name."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent


def _load(script):
    spec = importlib.util.spec_from_file_location(f"{script}_core_exact_name", SCRIPTS / script / "core.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("script", ["cip", "logo"])
def test_every_entry_is_found_by_its_own_name(script):
    core = _load(script)
    wrong = {}
    for domain, config in core.CSV_CONFIG.items():
        column = config["output_cols"][0]
        for row in core._load_csv(core.DATA_DIR / config["file"]):
            found = core.search(row[column].lower(), domain, 1)["results"][0][column]
            if found != row[column]:
                wrong[row[column]] = found

    assert wrong == {}


def test_cip_brief_recommends_the_deliverables_of_the_industry():
    # The Legal row lists "Letterhead certificates folders office".
    brief = _load("cip").get_cip_brief("Demo", "legal")

    assert brief["recommended_deliverables"][0]["Deliverable"] == "Letterhead"


def test_related_entries_still_follow_the_exact_one():
    names = [r["Deliverable"] for r in _load("cip").search("letterhead", "deliverable")["results"]]

    assert names[0] == "Letterhead"
    assert "Document Template" in names[1:]
