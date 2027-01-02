#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Regression tests for the permissions of the files --persist writes.

They were published from a tempfile.NamedTemporaryFile, which is always 0600, so
nobody but the author could read them, and --force locked files that were
readable before.

Run with:
    python -m unittest discover -s scripts/tests -v
"""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SEARCH = Path(__file__).resolve().parent.parent / "search.py"


@unittest.skipIf(os.name == "nt", "Windows has no umask permission bits")
class TestPersistFileMode(unittest.TestCase):
    def persist(self, out, umask, *extra):
        # The shell sets the umask, so this process keeps its own
        subprocess.run(
            ["sh", "-c", f'umask {umask}; exec "$@"', "sh", sys.executable, str(SEARCH),
             "candle shop", "--design-system", "-p", "Candle Shop", "--persist", "--page", "checkout",
             "--tokens", "css", "--preview", "--output-dir", out, *extra],
            check=True, capture_output=True,
        )
        return {path.name: oct(path.stat().st_mode & 0o777)
                for path in Path(out).rglob("*") if path.is_file()}

    def test_persisted_files_follow_the_umask(self):
        names = ("MASTER.md", "checkout.md", "tokens.json", "tokens.css", "preview.html")
        for umask, mode in (("022", 0o644), ("077", 0o600)):
            with self.subTest(umask=umask), tempfile.TemporaryDirectory() as out:
                self.assertEqual(self.persist(out, umask), dict.fromkeys(names, oct(mode)))

    def test_force_keeps_files_readable(self):
        with tempfile.TemporaryDirectory() as out:
            master = Path(out) / "design-system" / "candle-shop" / "MASTER.md"
            master.parent.mkdir(parents=True)
            master.write_text("old", encoding="utf-8")
            master.chmod(0o644)
            self.assertEqual(self.persist(out, "022", "--force")["MASTER.md"], oct(0o644))
            self.assertNotEqual(master.read_text(encoding="utf-8"), "old")


if __name__ == "__main__":
    unittest.main()
