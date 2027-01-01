#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Smoke tests for the jinja3-htmx zero-JS Python stack preset (#377)."""

from __future__ import annotations

import json
import py_compile
import re
import sys
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = SCRIPTS_DIR.parent / "data"
STACK_DIR = DATA_DIR / "stacks" / "jinja3-htmx"
TEMPLATE_DIR = STACK_DIR / "templates" / "minimal-flask"

sys.path.insert(0, str(SCRIPTS_DIR))

from core import AVAILABLE_STACKS, search_stack  # noqa: E402

FORBIDDEN_SUFFIXES = {".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx"}
FORBIDDEN_FILENAMES = {
    "package.json",
    "package-lock.json",
    "yarn.lock",
    "pnpm-lock.yaml",
    "bun.lockb",
    "tsconfig.json",
}
FORBIDDEN_PREFIXES = ("vite.config.", "webpack.config.", "esbuild.config.")


class TestJinja3HtmxStack(unittest.TestCase):
    def test_stack_is_registered_and_searchable(self):
        self.assertIn("jinja3-htmx", AVAILABLE_STACKS)
        result = search_stack(
            "Jinja3 HTMX HTML fragment partial form validation",
            "jinja3-htmx",
            max_results=3,
        )
        self.assertNotIn("error", result)
        self.assertGreater(result["count"], 0)

    def test_manifest_and_constraint_files_exist(self):
        for rel in ("manifest.json", "techstack.md", "rules.md"):
            self.assertTrue((STACK_DIR / rel).is_file(), f"Missing {rel}")

        manifest = json.loads((STACK_DIR / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["id"], "jinja3-htmx")
        self.assertEqual(manifest["language"], "python")
        self.assertEqual(manifest["jsLevel"], "zero")
        self.assertTrue((STACK_DIR / manifest["constraintFile"]).is_file())
        self.assertTrue((STACK_DIR / manifest["rulesFile"]).is_file())
        self.assertTrue((STACK_DIR / manifest["quickstartTemplate"]).is_dir())

    def test_template_has_required_files_and_no_js_or_node_artifacts(self):
        required = (
            "app.py",
            "requirements.txt",
            "techstack.md",
            "templates/base.html",
            "templates/index.html",
            "templates/partials/form.html",
            "templates/partials/list.html",
        )
        for rel in required:
            self.assertTrue((TEMPLATE_DIR / rel).is_file(), f"Missing template file: {rel}")

        for path in STACK_DIR.rglob("*"):
            if not path.is_file():
                continue
            name = path.name.lower()
            self.assertNotIn(path.suffix.lower(), FORBIDDEN_SUFFIXES, f"Forbidden JS/TS file: {path}")
            self.assertNotIn(name, FORBIDDEN_FILENAMES, f"Forbidden Node file: {path}")
            self.assertFalse(
                name.startswith(FORBIDDEN_PREFIXES),
                f"Forbidden bundler config: {path}",
            )
            self.assertNotIn("node_modules", path.parts)

    def test_base_html_contains_only_htmx_script_tag(self):
        base_html = (TEMPLATE_DIR / "templates" / "base.html").read_text(encoding="utf-8")
        scripts = re.findall(r"<script\b[^>]*>", base_html, flags=re.IGNORECASE)
        self.assertEqual(len(scripts), 1, f"Expected exactly 1 script tag, got: {scripts}")
        self.assertIn("htmx", scripts[0].lower())

    def test_partials_do_not_extend_base_layout(self):
        for partial in (TEMPLATE_DIR / "templates" / "partials").glob("*.html"):
            text = partial.read_text(encoding="utf-8")
            self.assertNotIn("{% extends", text, f"Partial must return a fragment: {partial}")
            self.assertNotIn("<!doctype", text.lower(), f"Partial must not include doctype: {partial}")

    def test_requirements_are_python_only(self):
        reqs = (TEMPLATE_DIR / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("flask", reqs)
        self.assertIn("jinja2", reqs)
        for forbidden in ("node", "npm", "vite", "webpack", "esbuild"):
            self.assertNotIn(forbidden, reqs)

    def test_app_py_compiles_and_returns_html_fragments(self):
        app_path = TEMPLATE_DIR / "app.py"
        py_compile.compile(str(app_path), doraise=True)
        source = app_path.read_text(encoding="utf-8")
        self.assertIn('render_template("partials/list.html"', source)
        self.assertIn('render_template("partials/form.html"', source)
        self.assertIn('response.headers["HX-Retarget"] = "#item-form"', source)
        self.assertIn('response.headers["HX-Reswap"] = "outerHTML"', source)
        self.assertNotIn("jsonify", source)


if __name__ == "__main__":
    unittest.main()
