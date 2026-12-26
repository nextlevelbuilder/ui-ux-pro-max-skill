"""Regression tests for validate-tokens.cjs.

The validator used to skip any line containing ``var(--`` outright, so a
hardcoded value sharing a line with a token reference (extremely common in
real CSS, and universal in minified CSS where everything is one line) went
undetected. These tests drive the CLI via ``node`` and assert it flags such
cases. They are pytest-based so the repository's existing pytest CI runs them.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "validate-tokens.cjs"


def _run(tmp_path: Path, css: str, name: str = "sample.css") -> subprocess.CompletedProcess:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    (tmp_path / name).write_text(css, encoding="utf-8")
    return subprocess.run(
        [node, str(SCRIPT), "--dir", str(tmp_path)],
        capture_output=True,
        text=True,
        # validate-tokens.cjs prints emoji; without an explicit encoding Python
        # decodes the pipe with the locale codec (cp1252 on Windows), which
        # raises in the reader thread and leaves result.stdout set to None.
        encoding="utf-8",
    )


def test_flags_hardcoded_hex_sharing_line_with_token(tmp_path):
    """A hardcoded hex on the same line as a var() token is still a violation."""
    result = _run(
        tmp_path,
        ".btn { background: #FF6B6B; color: var(--color-primary); }\n",
    )
    assert "#FF6B6B" in result.stdout, result.stdout
    assert result.returncode == 1


def test_token_only_line_reports_no_violation(tmp_path):
    """A line that references only tokens produces no false positives."""
    result = _run(
        tmp_path,
        ".btn { background: var(--color-bg); color: var(--color-primary); }\n",
    )
    assert "No token violations" in result.stdout, result.stdout
    assert result.returncode == 0


def test_ignores_lines_inside_a_multiline_block_comment(tmp_path):
    """Only the code after the comment is scanned, not the comment body."""
    result = _run(
        tmp_path,
        "/**\n"
        " * Example: color: #ff0000;\n"
        " */\n"
        ".a { color: #123456; }\n",
    )
    assert "#123456" in result.stdout, result.stdout
    assert "#ff0000" not in result.stdout, result.stdout
    assert "Found 1 potential" in result.stdout, result.stdout
    assert result.returncode == 1


@pytest.mark.parametrize(
    "code",
    [
        ".a { color: var(--color-primary); /* was #2563EB */ }\n",
        ".a { color: var(--color-primary); /* was\n   #2563EB */ }\n",
        "const color = colors.primary; // was #2563EB\n",
    ],
)
def test_ignores_a_comment_behind_code(tmp_path, code):
    result = _run(tmp_path, code, "sample.scss")
    assert "No token violations" in result.stdout, result.stdout
    assert result.returncode == 0


@pytest.mark.parametrize(
    "css",
    [
        "/* Primary */ .a { color: #123456; }\n",
        "/* Primary\n   button */ .a { color: #123456; }\n",
    ],
)
def test_scans_code_behind_a_comment(tmp_path, css):
    """The rest of a line that starts with, or ends, a comment was skipped."""
    result = _run(tmp_path, css)
    assert "#123456" in result.stdout, result.stdout
    assert "Found 1 potential" in result.stdout, result.stdout


def test_strings_open_no_comment(tmp_path):
    """Globs and URLs hold comment marks; the code behind them is still scanned."""
    result = _run(
        tmp_path,
        "const files = 'src/*';\n"
        "const docs = \"https://example.com\"; const a = '#123456';\n"
        "const b = `#654321`; /* #000001 */\n",
        "sample.js",
    )
    assert "#123456" in result.stdout, result.stdout
    assert "#654321" in result.stdout, result.stdout
    assert "Found 2 potential" in result.stdout, result.stdout
    assert "Line 2" in result.stdout and "Line 3" in result.stdout, result.stdout
