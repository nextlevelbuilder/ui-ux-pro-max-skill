#!/usr/bin/env python3
"""Validate UI/UX Pro Max CSV data files.

Checks every CSV under src/ui-ux-pro-max/data for structural issues that
csv.DictReader otherwise accepts silently:
- UTF-8 BOM, NUL bytes, or invalid UTF-8
- duplicate, blank, or untrimmed header names
- rows with too many fields (unquoted commas)
- rows with too few fields (missing trailing columns)
- unexpected empty rows inside the dataset
- header-only files with no data rows
"""
from __future__ import annotations

import csv
import io
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = REPO_ROOT / "src" / "ui-ux-pro-max" / "data"

# Every CSV under data/ is a runtime dataset loaded by core.py.
# (Former reference-only notes design.csv/draft.csv were removed: they were
# unused by the runtime and contained prompt-shaped free-form text.)
REFERENCE_ONLY: set[Path] = set()


def validate_file(path: Path) -> list[str]:
    errors: list[str] = []
    rel = path.relative_to(REPO_ROOT)

    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        # core.py opens with encoding="utf-8", so a BOM turns the first key
        # into "\ufeff<Name>" and every DictReader lookup for <Name> fails.
        errors.append(f"{rel}: UTF-8 BOM at start of file (breaks DictReader column keys)")
    if b"\x00" in raw:
        errors.append(f"{rel}: NUL byte in file")

    try:
        # utf-8-sig lets us keep reporting structural issues when a BOM is
        # present; stripping NUL keeps csv.reader from aborting on that line.
        text = raw.decode("utf-8-sig").replace("\x00", "")
    except UnicodeDecodeError as exc:
        errors.append(f"{rel}: invalid UTF-8 ({exc})")
        return errors

    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        header = next(reader)
    except StopIteration:
        errors.append(f"{rel}: empty file")
        return errors

    if not header or all(not col.strip() for col in header):
        errors.append(f"{rel}: missing header")
        return errors

    normalized = [col.strip() for col in header]
    untrimmed = [idx + 1 for idx, col in enumerate(header) if col != col.strip()]
    if untrimmed:
        errors.append(f"{rel}: untrimmed header columns {untrimmed}")

    blank_headers = [idx + 1 for idx, col in enumerate(normalized) if not col]
    if blank_headers:
        errors.append(f"{rel}: blank header columns {blank_headers}")

    duplicates = sorted({col for col in normalized if col and normalized.count(col) > 1})
    if duplicates:
        errors.append(f"{rel}: duplicate headers {duplicates}")

    expected = len(header)
    data_rows = 0
    for line_no, row in enumerate(reader, start=2):
        data_rows += 1
        if not row or all(not cell.strip() for cell in row):
            errors.append(f"{rel}:{line_no}: blank row")
            continue
        actual = len(row)
        if actual != expected:
            errors.append(
                f"{rel}:{line_no}: expected {expected} fields, got {actual}"
            )

    if data_rows == 0:
        errors.append(f"{rel}: header-only file with no data rows")

    return errors


def main() -> int:
    if not DATA_DIR.exists():
        print(f"CSV data directory not found: {DATA_DIR}", file=sys.stderr)
        return 2

    errors: list[str] = []
    checked = 0
    for path in sorted(DATA_DIR.rglob("*.csv")):
        if path in REFERENCE_ONLY:
            continue
        checked += 1
        errors.extend(validate_file(path))

    if errors:
        print("CSV validation failed:", file=sys.stderr)
        for error in errors:
            print(f"  - {error}", file=sys.stderr)
        print(f"\nChecked {checked} runtime CSV files.", file=sys.stderr)
        return 1

    print(f"CSV validation passed: {checked} runtime CSV files checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
