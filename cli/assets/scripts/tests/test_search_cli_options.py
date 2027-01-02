#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for search.py CLI option validation (issue #609 item #5).

Incompatible combinations such as `--domain ... --stack ...` or passing
`--design-system`-only flags (`--density`, `--variance`, `--motion`,
`--persist`, etc.) without `--design-system` must fail with an explicit
usage error instead of silently switching modes or ignoring flags.

Note: `--design-system --stack ...` intentionally remains valid (exits 0
with a stderr note, tested by test_design_system_stack.py).

Run with:
    python3 -m unittest discover -s src/ui-ux-pro-max/scripts/tests -v
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
SEARCH = SCRIPTS_DIR / "search.py"
DESIGN_SYSTEM_QUERY = "platform engineer dashboard"


class TestSearchCliOptions(unittest.TestCase):
    def run_search(self, *args):
        return subprocess.run(
            [sys.executable, str(SEARCH), *map(str, args)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )

    def test_markup_examples_are_literal_code_in_markdown_but_raw_in_json(self):
        cases = [
            ("button disabled", "--stack", "html-tailwind", "Code Good", "<button"),
            ("form", "--domain", "web", "Code Example Bad", "<TextInput"),
        ]
        for query, flag, source, column, tag in cases:
            with self.subTest(source=source):
                args = (query, flag, source, "-n", "1")
                raw = self.run_search(*args, "--json")
                self.assertEqual(raw.returncode, 0, raw.stderr)
                snippet = json.loads(raw.stdout)["results"][0][column]
                self.assertTrue(snippet.startswith(tag), snippet)
                text = self.run_search(*args)
                self.assertEqual(text.returncode, 0, text.stderr)
                self.assertIn(f"- **{column}:** `{snippet}`", text.stdout.splitlines())

    def test_example_delimiters_preserve_backticks_and_line_breaks(self):
        sys.path.insert(0, str(SCRIPTS_DIR))
        try:
            from search import format_output
        finally:
            sys.path.pop(0)
        result = {
            "domain": "web", "query": "example", "file": "example.csv", "count": 1,
            "results": [{"Code Example Good": "`item`", "Code Example Bad": "first\n  second"}],
        }
        output = format_output(result)
        self.assertIn("- **Code Example Good:** `` `item` ``", output)
        self.assertIn("- **Code Example Bad:**\n  ```\n  first\n    second\n  ```", output)

    def test_domain_and_stack_together_fail_with_usage_error(self):
        proc = self.run_search("analytics dashboard", "--domain", "style", "--stack", "react", "--json")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--domain", proc.stderr)
        self.assertIn("--stack", proc.stderr)

    def test_domain_and_design_system_together_fail_with_usage_error(self):
        proc = self.run_search("analytics dashboard", "--domain", "style", "--design-system", "--json")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--domain", proc.stderr)
        self.assertIn("--design-system", proc.stderr)

    def test_design_dials_without_design_system_fail(self):
        cases = [
            ("--density", "10", "--domain", "style"),
            ("--variance", "5", "--domain", "style"),
            ("--motion", "5", "--domain", "style"),
            ("--density", "8", "--stack", "react"),
            ("--variance", "5", "--stack", "react"),
            ("--motion", "5", "--stack", "react"),
        ]
        for dial, val, mode_flag, mode_val in cases:
            with self.subTest(dial=dial, mode=mode_flag):
                proc = self.run_search("analytics dashboard", mode_flag, mode_val, dial, val, "--json")
                self.assertEqual(proc.returncode, 2)
                self.assertIn(dial, proc.stderr)
                self.assertIn("--design-system", proc.stderr)

    def test_design_system_only_options_without_design_system_fail(self):
        cases = [
            ("--persist", ["--persist"]),
            ("--page", ["--page", "checkout"]),
            ("--output-dir", ["--output-dir", "/tmp"]),
            ("--force", ["--force"]),
            ("--project-name", ["-p", "Demo App"]),
            ("--format", ["--format", "markdown"]),
            ("--ui-direction", ["--ui-direction", "ltr"]),
        ]
        for expected_flag, extra_args in cases:
            with self.subTest(flag=expected_flag):
                proc = self.run_search("analytics dashboard", "--domain", "style", *extra_args)
                self.assertEqual(proc.returncode, 2)
                self.assertIn(expected_flag, proc.stderr)
                self.assertIn("--design-system", proc.stderr)

    def test_valid_option_combinations_continue_to_succeed(self):
        cases = [
            ("analytics dashboard", "--domain", "style", "--json"),
            ("analytics dashboard", "--stack", "react", "--json"),
            ("analytics dashboard", "--design-system", "--density", "8", "--variance", "5", "--motion", "5", "--json"),
            ("analytics dashboard", "--design-system", "--format", "markdown"),
        ]
        for args in cases:
            with self.subTest(args=args):
                proc = self.run_search(*args)
                self.assertEqual(proc.returncode, 0, proc.stderr)

        # --design-system --stack intentionally succeeds with a stderr note
        proc = self.run_search("platform engineer dashboard", "--design-system", "--stack", "nextjs")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--stack", proc.stderr)
        self.assertIn("ignored", proc.stderr.lower())

    def test_max_results_with_design_system_emits_ignored_note(self):
        plain = self.run_search(DESIGN_SYSTEM_QUERY, "--design-system")
        self.assertEqual(plain.returncode, 0, plain.stderr)
        self.assertNotIn("ignored", plain.stderr.lower())

        proc = self.run_search(DESIGN_SYSTEM_QUERY, "--design-system", "-n", "5")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--max-results", proc.stderr)
        self.assertIn("ignored", proc.stderr.lower())
        self.assertEqual(proc.stdout, plain.stdout)

    def test_full_with_design_system_emits_ignored_note(self):
        plain = self.run_search(DESIGN_SYSTEM_QUERY, "--design-system")
        self.assertEqual(plain.returncode, 0, plain.stderr)

        proc = self.run_search(DESIGN_SYSTEM_QUERY, "--design-system", "--full")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--full", proc.stderr)
        self.assertIn("ignored", proc.stderr.lower())
        self.assertEqual(proc.stdout, plain.stdout)

    def test_max_results_still_limits_domain_and_stack_searches(self):
        cases = (
            ("dashboard", "--domain", "chart"),
            ("state management", "--stack", "react"),
        )
        for query, mode_flag, mode_val in cases:
            for limit in (1, 2):
                with self.subTest(mode=mode_flag, limit=limit):
                    proc = self.run_search(query, mode_flag, mode_val, "-n", limit, "--json")
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(json.loads(proc.stdout)["count"], limit)
                    self.assertNotIn("ignored", proc.stderr.lower())

    def test_ignored_note_keeps_design_system_json_stdout_valid(self):
        proc = self.run_search(DESIGN_SYSTEM_QUERY, "--design-system", "--json", "-n", "5")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--max-results", proc.stderr)
        self.assertIn("design_system", json.loads(proc.stdout))

    def test_page_without_persist_fails_in_design_system_mode(self):
        cases = (
            ("--design-system", "--page", "checkout"),
            ("--design-system", "--preview", "--page", "checkout"),
        )
        for flags in cases:
            with self.subTest(flags=flags):
                proc = self.run_search(DESIGN_SYSTEM_QUERY, *flags)
                self.assertEqual(proc.returncode, 2)
                self.assertIn("--page", proc.stderr)
                self.assertIn("--persist", proc.stderr)

    def test_output_dir_and_force_without_persist_or_preview_fail(self):
        cases = (
            (["--output-dir"], ["--output-dir", "/tmp"]),
            (["--force"], ["--force"]),
            (["--output-dir", "--force"], ["--output-dir", "/tmp", "--force"]),
        )
        for expected_flags, extra_args in cases:
            with self.subTest(extra_args=extra_args):
                proc = self.run_search(DESIGN_SYSTEM_QUERY, "--design-system", *extra_args)
                self.assertEqual(proc.returncode, 2)
                for flag in expected_flags:
                    self.assertIn(flag, proc.stderr)
                self.assertIn("--persist", proc.stderr)
                self.assertIn("--preview", proc.stderr)

    def test_persist_and_preview_flags_succeed_with_file_write_options(self):
        with tempfile.TemporaryDirectory() as tmp:
            persist_proc = self.run_search(
                DESIGN_SYSTEM_QUERY, "--design-system", "--persist",
                "-p", "Demo App", "--page", "checkout", "--output-dir", tmp, "--force",
            )
            self.assertEqual(persist_proc.returncode, 0, persist_proc.stderr)
            self.assertTrue((Path(tmp) / "design-system" / "demo-app" / "MASTER.md").exists())
            self.assertTrue((Path(tmp) / "design-system" / "demo-app" / "pages" / "checkout.md").exists())

            preview_proc = self.run_search(
                DESIGN_SYSTEM_QUERY, "--design-system", "--preview",
                "-p", "Demo App", "--output-dir", tmp, "--force",
            )
            self.assertEqual(preview_proc.returncode, 0, preview_proc.stderr)
            self.assertTrue((Path(tmp) / "preview.html").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
