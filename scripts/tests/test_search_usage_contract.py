"""search.py usage docstring must list every registered domain and stack."""

import importlib.util
import sys
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
RUNTIME = REPO / "src" / "ui-ux-pro-max" / "scripts"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SearchUsageContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(RUNTIME))
        cls.core = _load("core_for_search_usage_contract", RUNTIME / "core.py")
        cls.search = _load("search_for_search_usage_contract", RUNTIME / "search.py")

    def _doc_line(self, prefix):
        for line in (self.search.__doc__ or "").splitlines():
            if line.startswith(prefix):
                return line[len(prefix):]
        self.fail(f"usage docstring missing {prefix!r} line")

    def test_documented_domains_match_live_registry(self):
        documented = {
            item.strip() for item in self._doc_line("Domains:").split(",") if item.strip()
        }
        self.assertEqual(documented, set(self.core.CSV_CONFIG))

    def test_documented_stacks_match_live_registry(self):
        documented = {
            item.strip() for item in self._doc_line("Stacks:").split(",") if item.strip()
        }
        self.assertEqual(documented, set(self.core.AVAILABLE_STACKS))

    def test_no_unresolved_placeholders_in_docstring(self):
        self.assertNotIn("{DOMAINS}", self.search.__doc__ or "")
        self.assertNotIn("{STACKS}", self.search.__doc__ or "")


if __name__ == "__main__":
    unittest.main()
