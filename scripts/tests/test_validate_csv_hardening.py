"""The CSV structural gate must reject silent corruption, not just bad field counts.

Regression for #860. `scripts/validate-csv.py` feeds `verify:data`, so anything
it accepts ships as a runtime dataset. It used to pass files with a UTF-8 BOM
(which makes `core.py`'s DictReader expose '\\ufeff<col>' instead of '<col>'),
NUL bytes, untrimmed header cells, or a header with zero data rows.
"""

import importlib.util
import tempfile
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
SPEC = importlib.util.spec_from_file_location(
    "validate_csv_gate", REPO / "scripts" / "validate-csv.py"
)
validate_csv = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(validate_csv)


class CsvValidatorHardeningTest(unittest.TestCase):
    def setUp(self):
        # validate_file() reports paths relative to the repository root, so the
        # fixtures must live inside it. Keeping them outside data/ avoids being
        # picked up by main()'s data/ rglob if a test is interrupted.
        self.tmp = tempfile.TemporaryDirectory(dir=REPO, prefix=".csv-validate-")
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, content):
        path = self.dir / name
        if isinstance(content, str):
            path.write_bytes(content.encode("utf-8"))
        else:
            path.write_bytes(content)
        return path

    def test_clean_csv_passes(self):
        path = self.write("clean.csv", "Name,Keywords\nMinimalism,clean simple\n")
        self.assertEqual(validate_csv.validate_file(path), [])

    def test_utf8_bom_is_rejected(self):
        path = self.write("bom.csv", b"\xef\xbb\xbfName,Keywords\nA,alpha\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("UTF-8 BOM" in err for err in errors), errors)

    def test_nul_byte_is_rejected(self):
        path = self.write("nul.csv", b"Name,Keywords\nA,al\x00pha\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("NUL byte" in err for err in errors), errors)
        # The structural scan still completes rather than aborting on the NUL.
        self.assertEqual([err for err in errors if "expected" in err], [])

    def test_invalid_utf8_is_rejected_cleanly(self):
        path = self.write("invalid.csv", b"Name,Keywords\nA,\xff\xfe\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("invalid UTF-8" in err for err in errors), errors)

    def test_untrimmed_header_is_rejected(self):
        path = self.write("spaces.csv", " Name,Keywords\nA,alpha\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("untrimmed header columns [1]" in err for err in errors), errors)

    def test_duplicate_header_after_trim_is_rejected(self):
        path = self.write("dup.csv", " Name ,Name\nA,alpha\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("duplicate headers ['Name']" in err for err in errors), errors)

    def test_header_only_file_is_rejected(self):
        path = self.write("empty.csv", "Name,Keywords\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("no data rows" in err for err in errors), errors)

    def test_existing_field_count_and_blank_row_checks_still_work(self):
        path = self.write("fields.csv", "Name,Keywords\nA\n\nB,x,y\n")
        errors = validate_csv.validate_file(path)
        self.assertTrue(any("expected 2 fields, got 1" in err for err in errors), errors)
        self.assertTrue(any("blank row" in err for err in errors), errors)
        self.assertTrue(any("expected 2 fields, got 3" in err for err in errors), errors)


if __name__ == "__main__":
    unittest.main()
