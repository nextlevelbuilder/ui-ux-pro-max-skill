"""A skill installed outside the project must still write into the project."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent


def test_demo_deck_is_written_to_the_project_not_the_install_folder(tmp_path):
    install = tmp_path / "plugin" / ".claude" / "skills" / "design-system" / "scripts"
    install.mkdir(parents=True)
    script = shutil.copy(SCRIPTS / "generate-slide.py", install)
    project = tmp_path / "project"
    (project / "assets").mkdir(parents=True)
    tokens = project / "assets" / "design-tokens.css"
    tokens.write_text(":root{}", encoding="utf-8")
    env = {k: v for k, v in os.environ.items() if k != "DESIGN_SYSTEM_PROJECT_ROOT"}

    result = subprocess.run(
        [sys.executable, str(script), "--demo"], cwd=project, env=env,
        capture_output=True, encoding="utf-8", errors="replace",
    )

    assert result.returncode == 0, result.stderr
    decks = list((project / "assets" / "designs" / "slides").glob("demo-pitch-*.html"))
    assert len(decks) == 1, result.stdout
    assert 'href="../../design-tokens.css"' in decks[0].read_text(encoding="utf-8")
    assert not (tmp_path / "plugin" / "assets").exists()
