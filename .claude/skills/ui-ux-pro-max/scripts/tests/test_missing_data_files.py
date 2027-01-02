#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for missing/unreadable data files (issue #651, item 1).

Both `search.py` and `design_system.py` used to exit 0 when a CSV under data/
was missing: search printed "Error: File not found: ..." (or {"error": ...} with
--json) and design_system silently produced a degraded recommendation with
fallback defaults. For a skill whose output an AI agent acts on, a silent
fallback is indistinguishable from a real recommendation.

The CLI must now report the error on stderr and exit non-zero for text and
--json output, in domain, stack and --design-system modes.

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SCRIPTS_DIR.parent / "data"


class MissingDataFilesTest(unittest.TestCase):
    def make_install(self, tmp: Path, missing=()):
        """Copy scripts + data into an isolated install and remove `missing`."""
        skill = tmp / "skill"
        shutil.copytree(
            SCRIPTS_DIR,
            skill / "scripts",
            ignore=shutil.ignore_patterns("tests", "__pycache__"),
        )
        shutil.copytree(DATA_DIR, skill / "data")
        for relative in missing:
            (skill / "data" / relative).unlink()
        return skill / "scripts" / "search.py"

    def run_search(self, script: Path, *args: str):
        return subprocess.run(
            [sys.executable, "-B", str(script), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def test_domain_search_missing_data_file_fails_text_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp), missing=("ux-guidelines.csv",))

            text = self.run_search(script, "focus ring", "--domain", "ux")
            self.assertEqual(text.returncode, 1, text.stdout + text.stderr)
            self.assertEqual(text.stdout.strip(), "")
            self.assertIn("Error:", text.stderr)
            self.assertIn("ux-guidelines.csv", text.stderr)

            as_json = self.run_search(script, "focus ring", "--domain", "ux", "--json")
            self.assertEqual(as_json.returncode, 1, as_json.stdout + as_json.stderr)
            payload = json.loads(as_json.stdout)
            self.assertIn("ux-guidelines.csv", payload["error"])
            self.assertEqual(payload["domain"], "ux")
            self.assertIn("Error:", as_json.stderr)

    def test_stack_search_missing_data_file_fails_text_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp), missing=("stacks/react.csv",))

            text = self.run_search(script, "component", "--stack", "react")
            self.assertEqual(text.returncode, 1, text.stdout + text.stderr)
            self.assertEqual(text.stdout.strip(), "")
            self.assertIn("react.csv", text.stderr)

            as_json = self.run_search(script, "component", "--stack", "react", "--json")
            self.assertEqual(as_json.returncode, 1, as_json.stdout + as_json.stderr)
            payload = json.loads(as_json.stdout)
            self.assertIn("react.csv", payload["error"])
            self.assertEqual(payload["stack"], "react")

    def test_design_system_missing_required_data_file_fails(self):
        for missing in (
            "styles.csv",
            "products.csv",
            "colors.csv",
            "typography.csv",
            "ui-reasoning.csv",
            "landing.csv",
        ):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as tmp:
                script = self.make_install(Path(tmp), missing=(missing,))

                proc = self.run_search(script, "saas dashboard", "--design-system")

                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertEqual(proc.stdout.strip(), "")
                self.assertIn(missing, proc.stderr)
                self.assertNotIn("RECOMMENDED DESIGN SYSTEM", proc.stdout)

    def test_design_system_json_reports_missing_data_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp), missing=("colors.csv",))

            proc = self.run_search(script, "saas dashboard", "--design-system", "--json")

            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            payload = json.loads(proc.stdout)
            self.assertIn("colors.csv", payload["error"])
            self.assertIn("Error:", proc.stderr)

    def test_design_system_requires_motion_csv_only_with_motion_dial(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp), missing=("motion.csv",))

            with_motion = self.run_search(
                script, "saas dashboard", "--design-system", "--motion", "5"
            )
            self.assertEqual(
                with_motion.returncode, 1, with_motion.stdout + with_motion.stderr
            )
            self.assertIn("motion.csv", with_motion.stderr)

            without_motion = self.run_search(script, "saas dashboard", "--design-system")
            self.assertEqual(
                without_motion.returncode, 0, without_motion.stdout + without_motion.stderr
            )

    def test_design_system_unreadable_data_file_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp))
            (script.parent.parent / "data" / "styles.csv").write_bytes(
                b"\xff\xfe\x00\x01not utf-8"
            )

            proc = self.run_search(script, "saas dashboard", "--design-system")

            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("Unable to read required data file", proc.stderr)
            self.assertIn("styles.csv", proc.stderr)
            self.assertNotIn("Traceback", proc.stderr)

    def test_wrong_width_rows_fail_in_all_modes(self):
        cases = (
            ("ux-guidelines.csv", "focus ring", "--domain", "ux"),
            ("stacks/react.csv", "component", "--stack", "react"),
            ("styles.csv", "saas dashboard", "--design-system"),
        )
        for relative, *args in cases:
            for delta in (-1, 1, None):
                with self.subTest(file=relative, delta=delta), tempfile.TemporaryDirectory() as tmp:
                    script = self.make_install(Path(tmp))
                    catalog = script.parent.parent / "data" / relative
                    with catalog.open(encoding="utf-8", newline="") as f:
                        width = len(next(csv.reader(f)))
                    with catalog.open("a", encoding="utf-8", newline="") as f:
                        f.write("\n")
                        # A whitespace-only line is a one-field record, not an empty cell.
                        row = ["  "] if delta is None else ["value"] * (width + delta)
                        csv.writer(f).writerow(row)

                    for output in ([], ["--json"]):
                        proc = self.run_search(script, *args, *output)
                        self.assertEqual(proc.returncode, 1)
                        self.assertIn(catalog.name, proc.stderr)
                        self.assertIn(f"expected {width} fields", proc.stderr)
                        self.assertNotIn("Traceback", proc.stderr)
                        if output:
                            self.assertIn(catalog.name, json.loads(proc.stdout)["error"])
                        else:
                            self.assertEqual(proc.stdout, "")

    def test_empty_cells_and_quoted_commas_are_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp))
            catalog = script.parent.parent / "data" / "ux-guidelines.csv"
            with catalog.open(encoding="utf-8", newline="") as f:
                header = next(csv.reader(f))
            with catalog.open("a", encoding="utf-8", newline="") as f:
                f.write("\n")
                csv.DictWriter(f, fieldnames=header).writerow({"Issue": "Zephyr, Quokka"})
            proc = self.run_search(script, "zephyr quokka", "--domain", "ux", "--json")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)["results"][0]
            self.assertEqual(result["Issue"], "Zephyr, Quokka")
            self.assertEqual(result["Description"], "")

    def test_valid_data_still_succeeds(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = self.make_install(Path(tmp))

            domain = self.run_search(script, "focus ring", "--domain", "ux", "--json")
            self.assertEqual(domain.returncode, 0, domain.stderr)

            design = self.run_search(script, "saas dashboard", "--design-system")
            self.assertEqual(design.returncode, 0, design.stderr)
            self.assertIn("RECOMMENDED DESIGN SYSTEM", design.stdout)


if __name__ == "__main__":
    unittest.main()
