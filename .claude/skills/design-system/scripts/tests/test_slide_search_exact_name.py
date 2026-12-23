"""search must find an entry by its own name."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from slide_search_core import CSV_CONFIG, DATA_DIR, _load_csv, search  # noqa: E402


def test_every_entry_is_found_by_its_own_name():
    wrong = {}
    for domain, config in CSV_CONFIG.items():
        column = config["output_cols"][0]
        for row in _load_csv(DATA_DIR / config["file"]):
            found = search(row[column].lower(), domain, 1)["results"][0][column]
            if found != row[column]:
                wrong[row[column]] = found

    assert wrong == {}
