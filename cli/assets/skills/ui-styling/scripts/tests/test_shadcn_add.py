"""Tests for shadcn_add.py"""

import json
import os
import subprocess
from pathlib import Path
from unittest.mock import MagicMock, mock_open, patch

import pytest

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from shadcn_add import ShadcnInstaller


class TestShadcnInstaller:
    """Test ShadcnInstaller class."""

    @pytest.fixture
    def temp_project(self, tmp_path):
        """Create temporary project structure."""
        project_root = tmp_path / "test-project"
        project_root.mkdir()

        # Create components.json
        components_json = project_root / "components.json"
        components_json.write_text(
            json.dumps({
                "style": "new-york",
                "aliases": {
                    "components": "@/components",
                    "utils": "@/lib/utils"
                }
            })
        )

        # Create components directory
        ui_dir = project_root / "components" / "ui"
        ui_dir.mkdir(parents=True)

        return project_root

    def test_init_default_project_root(self):
        """Test initialization with default project root."""
        installer = ShadcnInstaller()
        assert installer.project_root == Path.cwd()
        assert installer.dry_run is False

    def test_init_custom_project_root(self, tmp_path):
        """Test initialization with custom project root."""
        installer = ShadcnInstaller(project_root=tmp_path)
        assert installer.project_root == tmp_path

    def test_init_dry_run(self):
        """Test initialization with dry run mode."""
        installer = ShadcnInstaller(dry_run=True)
        assert installer.dry_run is True

    def test_check_shadcn_config_exists(self, temp_project):
        """Test checking for existing shadcn config."""
        installer = ShadcnInstaller(project_root=temp_project)
        assert installer.check_shadcn_config() is True

    def test_check_shadcn_config_not_exists(self, tmp_path):
        """Test checking for non-existent shadcn config."""
        installer = ShadcnInstaller(project_root=tmp_path)
        assert installer.check_shadcn_config() is False

    def test_get_installed_components_empty(self, temp_project):
        """Test getting installed components when none exist."""
        installer = ShadcnInstaller(project_root=temp_project)
        installed = installer.get_installed_components()
        assert installed == []

    def test_get_installed_components_with_files(self, temp_project):
        """Test getting installed components when files exist."""
        ui_dir = temp_project / "components" / "ui"

        # Create component files
        (ui_dir / "button.tsx").write_text("export const Button = () => {}")
        (ui_dir / "card.tsx").write_text("export const Card = () => {}")

        installer = ShadcnInstaller(project_root=temp_project)
        installed = installer.get_installed_components()

        assert sorted(installed) == ["button", "card"]

    @pytest.mark.parametrize(
        "aliases, ui_path",
        [
            ({"components": "@/components", "ui": "@/components/ui"}, "src/components/ui"),
            ({"components": "~/components"}, "components/ui"),
            ({"components": "@/components", "ui": "@/components/shadcn"}, "components/shadcn"),
        ],
    )
    def test_get_installed_components_resolves_aliases(self, tmp_path, aliases, ui_path):
        """Installed components are found under src/, ~/ and custom ui aliases."""
        (tmp_path / "components.json").write_text(json.dumps({"aliases": aliases}))
        ui_dir = tmp_path / ui_path
        ui_dir.mkdir(parents=True)
        (ui_dir / "button.tsx").write_text("export const Button = () => {}")

        installer = ShadcnInstaller(project_root=tmp_path)

        assert installer.get_installed_components() == ["button"]

    @pytest.fixture
    def jsx_project(self, temp_project):
        """A project with "tsx": false, where shadcn writes components as .jsx."""
        components_json = temp_project / "components.json"
        config = json.loads(components_json.read_text())
        components_json.write_text(json.dumps({**config, "tsx": False}))
        (temp_project / "components" / "ui" / "button.jsx").write_text("export const Button = () => {}")
        return temp_project

    def test_get_installed_components_reads_jsx_when_tsx_is_false(self, jsx_project):
        """Components of a JavaScript project are found."""
        installer = ShadcnInstaller(project_root=jsx_project)

        assert installer.get_installed_components() == ["button"]

    @patch("subprocess.run")
    def test_add_components_already_installed_as_jsx(self, mock_run, jsx_project):
        """An installed .jsx component is not added again without --overwrite."""
        installer = ShadcnInstaller(project_root=jsx_project)
        success, message = installer.add_components(["button"])

        assert success is False
        assert "already installed" in message
        mock_run.assert_not_called()

    def test_list_installed_reads_jsx_when_tsx_is_false(self, jsx_project):
        """--list shows the components of a JavaScript project."""
        installer = ShadcnInstaller(project_root=jsx_project)
        success, message = installer.list_installed()

        assert success is True
        assert "button" in message

    def test_get_installed_components_no_config(self, tmp_path):
        """Test getting installed components without config."""
        installer = ShadcnInstaller(project_root=tmp_path)
        installed = installer.get_installed_components()
        assert installed == []

    def test_add_components_no_components(self, temp_project):
        """Test adding components with empty list."""
        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components([])

        assert success is False
        assert "No components specified" in message

    def test_add_components_no_config(self, tmp_path):
        """Test adding components without shadcn config."""
        installer = ShadcnInstaller(project_root=tmp_path)
        success, message = installer.add_components(["button"])

        assert success is False
        assert "not initialized" in message

    def test_add_components_already_installed(self, temp_project):
        """Test adding components that are already installed."""
        ui_dir = temp_project / "components" / "ui"
        (ui_dir / "button.tsx").write_text("export const Button = () => {}")

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components(["button"])

        assert success is False
        assert "already installed" in message
        assert "button" in message

    def test_add_components_with_overwrite(self, temp_project):
        """Test adding components with overwrite flag."""
        ui_dir = temp_project / "components" / "ui"
        (ui_dir / "button.tsx").write_text("export const Button = () => {}")

        installer = ShadcnInstaller(project_root=temp_project)

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                stdout="Component added successfully",
                returncode=0
            )

            success, message = installer.add_components(["button"], overwrite=True)

            assert success is True
            assert "Successfully added" in message
            mock_run.assert_called_once()

            # Verify --overwrite flag was passed
            call_args = mock_run.call_args[0][0]
            assert "--overwrite" in call_args

    def test_add_components_dry_run(self, temp_project):
        """Test adding components in dry run mode."""
        installer = ShadcnInstaller(project_root=temp_project, dry_run=True)
        success, message = installer.add_components(["button", "card"])

        assert success is True
        assert "Would run:" in message
        assert "button" in message
        assert "card" in message

    @patch("subprocess.run")
    def test_add_components_success(self, mock_run, temp_project):
        """Test successful component addition."""
        mock_run.return_value = MagicMock(
            stdout="Components added successfully",
            stderr="",
            returncode=0
        )

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components(["button", "card"])

        assert success is True
        assert "Successfully added" in message
        assert "button" in message
        assert "card" in message

        # Verify correct command was called
        mock_run.assert_called_once()
        call_args = mock_run.call_args[0][0]
        assert call_args[1:3] == ["shadcn@2.3.0", "add"]
        assert "button" in call_args
        assert "card" in call_args

    @patch("shutil.which", return_value="C:/nodejs/npx.CMD")
    @patch("subprocess.run")
    def test_npx_resolved_through_path(self, mock_run, mock_which, temp_project):
        """npx is npx.cmd on Windows; the bare name is not found by CreateProcess."""
        mock_run.return_value = MagicMock(stdout="", stderr="", returncode=0)

        installer = ShadcnInstaller(project_root=temp_project)
        installer.add_components(["button"])
        installer.add_all_components()

        mock_which.assert_called_with("npx")
        executables = [call[0][0][0] for call in mock_run.call_args_list]
        assert executables == ["C:/nodejs/npx.CMD"] * 2

    @pytest.mark.parametrize("name", ["x&echo.>marker.txt", "a|b", "a^b", "%PATH%", 'a"b', "a\nb", "(a)", "a!b"])
    @patch("subprocess.run")
    def test_add_components_rejects_shell_metacharacters(self, mock_run, name, temp_project):
        """npx.cmd runs through cmd.exe, so unsafe component names are refused."""
        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components([name])

        assert success is False
        assert "Invalid component name" in message
        mock_run.assert_not_called()

    @patch("subprocess.run")
    def test_unsafe_shadcn_version_in_package_json_falls_back(self, mock_run, temp_project):
        """A package.json version with shell metacharacters is not passed to npx."""
        (temp_project / "package.json").write_text(
            json.dumps({"devDependencies": {"shadcn": "2.3.0&echo.>pwn.txt"}}),
            encoding="utf-8",
        )
        mock_run.return_value = MagicMock(stdout="", stderr="", returncode=0)

        installer = ShadcnInstaller(project_root=temp_project)
        assert installer._get_shadcn_version() == "2.3.0"
        installer.add_components(["button"])
        assert mock_run.call_args[0][0][1] == "shadcn@2.3.0"

    @patch("subprocess.run")
    def test_add_components_subprocess_error(self, mock_run, temp_project):
        """Test component addition with subprocess error."""
        mock_run.side_effect = subprocess.CalledProcessError(
            1, "cmd", stderr="Error occurred"
        )

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components(["button"])

        assert success is False
        assert "Failed to add" in message

    @patch("subprocess.run")
    def test_add_components_npx_not_found(self, mock_run, temp_project):
        """Test component addition when npx is not found."""
        mock_run.side_effect = FileNotFoundError()

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components(["button"])

        assert success is False
        assert "npx not found" in message

    @pytest.mark.parametrize(
        "stdout, question",
        [
            (
                "\x1b[?25l\x1b[2K\x1b[1G\x1b[36m?\x1b[39m \x1b[1mThe file button.tsx already exists. "
                "Would you like to overwrite?\x1b[22m \x1b[90m\u203a\x1b[39m \x1b[90m(y/N)\x1b[39m",
                "The file button.tsx already exists. Would you like to overwrite?",
            ),
            (
                "\nIt looks like you are using React 19. \n\n"
                "\x1b[?25l\x1b[36m?\x1b[39m \x1b[1mHow would you like to proceed?\x1b[22m \x1b[90m\u00bb\x1b[39m "
                "\x1b[90m- Use arrow-keys. Return to submit.\x1b[39m\n    Use --legacy-peer-deps\n",
                "How would you like to proceed?",
            ),
        ],
        ids=["edited-file", "react-19-on-windows"],
    )
    @patch("subprocess.run")
    def test_unanswered_question_is_not_a_success(self, mock_run, stdout, question, temp_project):
        """shadcn exits with status 0 when nobody answers its question."""
        mock_run.return_value = MagicMock(stdout=stdout, stderr="", returncode=0)

        installer = ShadcnInstaller(project_root=temp_project)
        npx = f"npx shadcn@{installer._get_shadcn_version()} add"
        for (success, message), command in (
            (installer.add_components(["alert-dialog", "card"]), f"{npx} alert-dialog card"),
            (installer.add_all_components(), f"{npx} --all"),
        ):
            assert success is False
            assert f"did not finish: {question}\n" in message
            assert message.endswith(command)

    @patch("subprocess.run")
    def test_npx_does_not_wait_for_input(self, mock_run, temp_project):
        """Its output is captured, so a question would wait without being seen."""
        mock_run.return_value = MagicMock(stdout="", stderr="", returncode=0)

        installer = ShadcnInstaller(project_root=temp_project)
        installer.add_components(["button"])
        installer.add_all_components()

        assert [call[1].get("stdin") for call in mock_run.call_args_list] == [subprocess.DEVNULL] * 2

    @patch("subprocess.run")
    def test_question_mark_in_normal_output_is_a_success(self, mock_run, temp_project):
        """Only an open question of the CLI counts, not any question mark."""
        output = "  - components/ui/card.tsx\nNeed help? See Docs \u203a Card\n"
        mock_run.return_value = MagicMock(stdout=output, stderr="", returncode=0)

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_components(["card"])

        assert success is True
        assert output in message

    def test_add_all_components_no_config(self, tmp_path):
        """Test adding all components without config."""
        installer = ShadcnInstaller(project_root=tmp_path)
        success, message = installer.add_all_components()

        assert success is False
        assert "not initialized" in message

    def test_add_all_components_dry_run(self, temp_project):
        """Test adding all components in dry run mode."""
        installer = ShadcnInstaller(project_root=temp_project, dry_run=True)
        success, message = installer.add_all_components()

        assert success is True
        assert "Would run:" in message
        assert "--all" in message

    @patch("subprocess.run")
    def test_add_all_components_success(self, mock_run, temp_project):
        """Test successful addition of all components."""
        mock_run.return_value = MagicMock(
            stdout="All components added",
            returncode=0
        )

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.add_all_components()

        assert success is True
        assert "Successfully added all" in message

        # Verify --all flag was passed
        call_args = mock_run.call_args[0][0]
        assert "--all" in call_args

    def test_list_installed_no_config(self, tmp_path):
        """Test listing installed components without config."""
        installer = ShadcnInstaller(project_root=tmp_path)
        success, message = installer.list_installed()

        assert success is False
        assert "not initialized" in message

    def test_list_installed_empty(self, temp_project):
        """Test listing installed components when none exist."""
        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.list_installed()

        assert success is True
        assert "No components installed" in message

    def test_list_installed_with_components(self, temp_project):
        """Test listing installed components when they exist."""
        ui_dir = temp_project / "components" / "ui"
        (ui_dir / "button.tsx").write_text("export const Button = () => {}")
        (ui_dir / "card.tsx").write_text("export const Card = () => {}")

        installer = ShadcnInstaller(project_root=temp_project)
        success, message = installer.list_installed()

        assert success is True
        assert "button" in message
        assert "card" in message


def test_main_survives_non_utf8_stdout(tmp_path):
    """npx output can contain U+FFFD; printing it must not crash on a cp1252 pipe."""
    (tmp_path / "components.json").write_text("{}", encoding="utf-8")
    script = Path(__file__).resolve().parent.parent / "shadcn_add.py"
    # subprocess.run is replaced, so the real npx is never started.
    driver = (
        "import sys, subprocess\n"
        "from types import SimpleNamespace\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "import shadcn_add\n"
        "subprocess.run = lambda *a, **k: SimpleNamespace(stdout='done \ufffd', stderr='')\n"
        "sys.argv = ['shadcn_add.py', 'button', '--project-root', sys.argv[2]]\n"
        "shadcn_add.main()\n"
    )
    env = dict(os.environ)
    # PYTHONIOENCODING=cp1252 reproduces a Windows console/pipe on any platform.
    env.update({"PYTHONUTF8": "0", "PYTHONIOENCODING": "cp1252"})
    result = subprocess.run(
        [sys.executable, "-c", driver, str(script.parent), str(tmp_path)],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env=env,
        encoding="utf-8",
        errors="replace",
    )

    assert "UnicodeEncodeError" not in result.stderr, result.stderr
    assert result.returncode == 0, result.stderr
    assert "Successfully added" in result.stdout
