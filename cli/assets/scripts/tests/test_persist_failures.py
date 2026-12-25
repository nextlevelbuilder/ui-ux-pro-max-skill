"""Regression tests for failed design-system writes."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SCRIPTS))

from design_system import generate_design_system
from preview import write_preview_html


class TestPersistFailures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "design-system" / "demo"
        self.folder.mkdir(parents=True)
        self.master = self.folder / "MASTER.md"
        self.page = self.folder / "pages" / "checkout.md"

    def persist(self, **kwargs):
        return generate_design_system(
            "shop", "Demo", output_dir=str(self.root), persist=True, **kwargs
        )["persistence"]

    def assertFailure(self, result, path, created):
        self.assertEqual(result["status"], "partial_error" if created else "error")
        self.assertEqual(result["created_files"], list(map(str, created)))
        self.assertEqual([e["path"] for e in result["errors"]], [str(path)])
        self.assertTrue(result["errors"][0]["reason"])

    def test_page_directory_preserves_published_master(self):
        self.page.mkdir(parents=True)
        for force in (False, True):
            with self.subTest(force=force):
                if force:
                    self.master.write_text("old", encoding="utf-8")
                result = self.persist(page="Checkout", force=force)
                self.assertFailure(result, self.page, [self.master])
                self.assertIn("Demo", self.master.read_text(encoding="utf-8"))
                self.assertTrue(self.page.is_dir())

    def test_cleanup_failure_preserves_published_master(self):
        with patch("design_system.os.unlink", side_effect=OSError("cleanup failed")):
            result = self.persist()
        self.assertFailure(result, self.master, [self.master])
        self.assertIn("cleanup failed", result["errors"][0]["reason"])
        self.assertIn("Demo", self.master.read_text(encoding="utf-8"))

    def test_directory_created_during_link(self):
        def collide(src, dst):
            dst.mkdir()
            raise FileExistsError("collision")

        with patch("design_system.os.link", side_effect=collide):
            self.assertFailure(self.persist(), self.master, [])

    def test_multiple_failures_are_reported(self):
        self.master.mkdir()
        self.page.mkdir(parents=True)
        result = self.persist(page="Checkout")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["created_files"], [])
        self.assertEqual([e["path"] for e in result["errors"]],
                         [str(self.master), str(self.page)])

    def test_failed_token_write_continues_with_css_and_page(self):
        link = os.link

        def publish(src, dst):
            if dst.name == "tokens.json":
                raise PermissionError("denied")
            link(src, dst)

        with patch("design_system.os.link", side_effect=publish):
            result = self.persist(page="Checkout", token_format="css")
        self.assertFailure(result, self.folder / "tokens.json",
                           [self.master, self.folder / "tokens.css", self.page])
        self.assertIn("denied", result["errors"][0]["reason"])

    def test_all_failed_or_skipped_and_failed(self):
        self.master.mkdir()
        self.assertFailure(self.persist(), self.master, [])
        self.page.parent.mkdir(exist_ok=True)
        self.page.write_text("existing", encoding="utf-8")
        self.assertFailure(self.persist(page="Checkout"), self.master, [])
        self.assertEqual(self.page.read_text(encoding="utf-8"), "existing")

    def test_parent_creation_failure(self):
        self.page.parent.write_text("blocked", encoding="utf-8")
        self.assertFailure(self.persist(page="Checkout"), self.page, [self.master])

    @unittest.skipUnless(hasattr(os, "mkfifo"), "requires FIFO support")
    def test_fifo_is_never_skipped_or_overwritten(self):
        os.mkfifo(self.master)
        for force in (False, True):
            self.assertFailure(self.persist(force=force), self.master, [])
            self.assertTrue(self.master.is_fifo())

    def test_preview_io_error(self):
        with patch("tempfile.tempdir", str(self.root)), patch(
            "preview.os.fsync", side_effect=OSError("disk full")
        ):
            for output in (None, str(self.root)):
                with self.subTest(output=output):
                    result = write_preview_html({}, output_dir=output)
                    self.assertFailure(result, result["preview_file"], [])
                    self.assertEqual(Path(result["preview_file"]).parent, self.root)
                    self.assertFalse(Path(result["preview_file"]).exists())
                    self.assertIn("disk full", result["errors"][0]["reason"])

    def test_cli_partial_and_preview_failures(self):
        self.page.mkdir(parents=True)
        preview = self.folder / "preview.html"
        preview.mkdir()
        for flag, key, path in [(["--page", "Checkout"], "persistence", self.page),
                                (["--preview"], "preview", preview)]:
            for as_json in (False, True):
                with self.subTest(key=key, as_json=as_json):
                    cmd = [sys.executable, str(SCRIPTS / "search.py"), "shop",
                           "--design-system", "-p", "Demo", "--persist", "--force",
                           "-o", str(self.root), *flag]
                    if as_json:
                        cmd.append("--json")
                    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
                    self.assertEqual(proc.returncode, 1)
                    self.assertNotIn("Traceback", proc.stderr)
                    if as_json:
                        data = json.loads(proc.stdout)
                        self.assertIn("design_system", data)
                        self.assertFailure(data[key], path, [self.master] if key == "persistence" else [])
                        if key == "preview":
                            self.assertEqual(data["persistence"]["status"], "success")
                    else:
                        self.assertNotIn("✅", proc.stdout + proc.stderr)
                        self.assertIn(str(path), proc.stderr)
                        self.assertIn(str(self.master), proc.stderr)
