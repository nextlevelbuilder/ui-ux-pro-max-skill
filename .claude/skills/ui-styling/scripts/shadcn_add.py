#!/usr/bin/env python3
"""
shadcn/ui Component Installer

Add shadcn/ui components to project with automatic dependency handling.
Wraps shadcn CLI for programmatic component installation.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import List, Optional


# On Windows npx is npx.cmd, which runs through cmd.exe: anything that reaches
# its command line must not carry shell metacharacters.
_SAFE_VERSION = re.compile(r"^[0-9A-Za-z.+-]+$")
_UNSAFE_NAME = re.compile(r"[&|<>^%\"!()\x00-\x1f\x7f]")

# A question of the shadcn CLI, such as "? The file button.tsx already exists.
# Would you like to overwrite? ›" (Windows: "»"), and the color codes around it.
_ANSI_CODE = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_QUESTION = re.compile(r"^\? ([^›»]+) [›»]", re.MULTILINE)


class ShadcnInstaller:
    """Handle shadcn/ui component installation."""

    def __init__(self, project_root: Optional[Path] = None, dry_run: bool = False):
        """
        Initialize installer.

        Args:
            project_root: Project root directory (default: current directory)
            dry_run: If True, show actions without executing
        """
        self.project_root = project_root or Path.cwd()
        self.dry_run = dry_run
        self.components_json = self.project_root / "components.json"

    def check_shadcn_config(self) -> bool:
        """
        Check if shadcn is initialized in project.

        Returns:
            True if components.json exists
        """
        return self.components_json.exists()

    def get_installed_components(self) -> List[str]:
        """
        Get list of already installed components.

        Returns:
            List of installed component names
        """
        if not self.check_shadcn_config():
            return []

        try:
            with open(self.components_json, encoding="utf-8") as f:
                config = json.load(f)

            aliases = config.get("aliases", {})
            if not isinstance(aliases, dict):
                return []
            ui_alias = aliases.get("ui") or (
                aliases.get("components", "components").rstrip("/") + "/ui"
            )
            if not isinstance(ui_alias, str) or not ui_alias:
                return []
            ui_dir = self._resolve_alias_dir(ui_alias)

            if ui_dir is None:
                return []

            # With "tsx": false, shadcn writes JavaScript components as .jsx.
            extension = "tsx" if config.get("tsx", True) else "jsx"
            return [f.stem for f in ui_dir.glob(f"*.{extension}") if f.is_file()]
        except (json.JSONDecodeError, KeyError, OSError, AttributeError, TypeError):
            return []

    def _resolve_alias_dir(self, alias: str) -> Optional[Path]:
        """Map a components.json import alias (e.g. "@/components/ui") to a directory.

        The "@/" and "~/" prefixes point at the project root, or at src/ when
        the project uses a src directory (the shadcn default for Next.js).
        """
        relative = alias[2:] if alias[:2] in ("@/", "~/") else alias
        for base in (self.project_root, self.project_root / "src"):
            candidate = base / relative
            if candidate.is_dir():
                return candidate
        return None

    def _get_shadcn_version(self) -> str:
        """Read shadcn version from project package.json; fall back to a pinned default."""
        pkg_json = self.project_root / "package.json"
        if pkg_json.exists():
            try:
                pkg = json.loads(pkg_json.read_text(encoding="utf-8"))
                if not isinstance(pkg, dict):
                    return "2.3.0"  # pinned fallback; update when newer stable release is needed
                for section in ("dependencies", "devDependencies"):
                    deps = pkg.get(section, {})
                    if not isinstance(deps, dict):
                        continue
                    version = deps.get("shadcn")
                    if version:
                        version = version.lstrip("^~>=<").split()[0]
                        if _SAFE_VERSION.match(version):
                            return version
            except (json.JSONDecodeError, KeyError, OSError, AttributeError, TypeError):
                pass
        return "2.3.0"  # pinned fallback; update when newer stable release is needed

    @staticmethod
    def _resolve_npx() -> str:
        """Return the full path of npx.

        On Windows npx is npx.cmd, which subprocess cannot find by the bare
        name "npx" (CreateProcess only appends .exe), so resolve it via PATH.
        """
        return shutil.which("npx") or "npx"

    def _unanswered_question(self, cmd: List[str], output: str) -> Optional[str]:
        """Return an error message if shadcn stopped at a question.

        Nobody can answer it here, and shadcn then exits with status 0 without
        finishing, so the exit status alone does not mean success.
        """
        question = _QUESTION.search(_ANSI_CODE.sub("", output))
        if not question:
            return None
        return (
            f"shadcn stopped at a question and did not finish: {question[1]}\n"
            f"Run this in a terminal in {self.project_root} and answer it there:\n"
            f"  {' '.join(['npx'] + cmd[1:])}"
        )

    def add_components(
        self, components: List[str], overwrite: bool = False
    ) -> tuple[bool, str]:
        """
        Add shadcn/ui components.

        Args:
            components: List of component names to add
            overwrite: If True, overwrite existing components

        Returns:
            Tuple of (success, message)
        """
        if not components:
            return False, "No components specified"

        invalid = [c for c in components if _UNSAFE_NAME.search(c)]
        if invalid:
            return False, f"Invalid component name: {invalid[0]!r}"

        if not self.check_shadcn_config():
            return (
                False,
                "shadcn not initialized. Run 'npx shadcn@latest init' first",
            )

        # Check which components already exist
        installed = self.get_installed_components()
        already_installed = [c for c in components if c in installed]

        if already_installed and not overwrite:
            return (
                False,
                f"Components already installed: {', '.join(already_installed)}. "
                "Use --overwrite to reinstall",
            )

        # Build command
        shadcn_version = self._get_shadcn_version()
        cmd = ["npx", f"shadcn@{shadcn_version}", "add"] + components

        if overwrite:
            cmd.append("--overwrite")

        if self.dry_run:
            return True, f"Would run: {' '.join(cmd)}"

        # Execute command
        cmd[0] = self._resolve_npx()
        try:
            result = subprocess.run(
                cmd,
                cwd=self.project_root,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            )

            question = self._unanswered_question(cmd, result.stdout)
            if question:
                return False, question

            success_msg = f"Successfully added components: {', '.join(components)}"
            if result.stdout:
                success_msg += f"\n\nOutput:\n{result.stdout}"

            return True, success_msg

        except subprocess.CalledProcessError as e:
            error_msg = f"Failed to add components: {e.stderr or e.stdout or str(e)}"
            return False, error_msg
        except FileNotFoundError:
            return False, "npx not found. Ensure Node.js is installed"

    def add_all_components(self, overwrite: bool = False) -> tuple[bool, str]:
        """
        Add all available shadcn/ui components.

        Args:
            overwrite: If True, overwrite existing components

        Returns:
            Tuple of (success, message)
        """
        if not self.check_shadcn_config():
            return (
                False,
                "shadcn not initialized. Run 'npx shadcn@latest init' first",
            )

        shadcn_version = self._get_shadcn_version()
        cmd = ["npx", f"shadcn@{shadcn_version}", "add", "--all"]

        if overwrite:
            cmd.append("--overwrite")

        if self.dry_run:
            return True, f"Would run: {' '.join(cmd)}"

        cmd[0] = self._resolve_npx()
        try:
            result = subprocess.run(
                cmd,
                cwd=self.project_root,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=True,
            )

            question = self._unanswered_question(cmd, result.stdout)
            if question:
                return False, question

            success_msg = "Successfully added all components"
            if result.stdout:
                success_msg += f"\n\nOutput:\n{result.stdout}"

            return True, success_msg

        except subprocess.CalledProcessError as e:
            error_msg = f"Failed to add all components: {e.stderr or e.stdout or str(e)}"
            return False, error_msg
        except FileNotFoundError:
            return False, "npx not found. Ensure Node.js is installed"

    def list_installed(self) -> tuple[bool, str]:
        """
        List installed components.

        Returns:
            Tuple of (success, message with component list)
        """
        if not self.check_shadcn_config():
            return False, "shadcn not initialized"

        installed = self.get_installed_components()

        if not installed:
            return True, "No components installed"

        return True, f"Installed components:\n" + "\n".join(f"  - {c}" for c in sorted(installed))


def main():
    """CLI entry point."""
    # npx output is decoded with errors="replace", so it can carry U+FFFD, and
    # print() raises UnicodeEncodeError on a cp1252 pipe or file (Windows
    # without PYTHONUTF8). Same intent as the guard in the cip scripts.
    for stream in (sys.stdout, sys.stderr):
        encoding = getattr(stream, "encoding", None)
        if encoding and encoding.lower().replace("-", "") != "utf8" and hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors=stream.errors)

    parser = argparse.ArgumentParser(
        description="Add shadcn/ui components to your project",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Add single component
  python shadcn_add.py button

  # Add multiple components
  python shadcn_add.py button card dialog

  # Add all components
  python shadcn_add.py --all

  # Overwrite existing components
  python shadcn_add.py button --overwrite

  # Dry run (show what would be done)
  python shadcn_add.py button card --dry-run

  # List installed components
  python shadcn_add.py --list
        """,
    )

    parser.add_argument(
        "components",
        nargs="*",
        help="Component names to add (e.g., button, card, dialog)",
    )

    parser.add_argument(
        "--all",
        action="store_true",
        help="Add all available components",
    )

    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing components",
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be done without executing",
    )

    parser.add_argument(
        "--list",
        action="store_true",
        help="List installed components",
    )

    parser.add_argument(
        "--project-root",
        type=Path,
        help="Project root directory (default: current directory)",
    )

    args = parser.parse_args()

    # Initialize installer
    installer = ShadcnInstaller(
        project_root=args.project_root,
        dry_run=args.dry_run,
    )

    # Handle list command
    if args.list:
        success, message = installer.list_installed()
        print(message)
        sys.exit(0 if success else 1)

    # Handle add all command
    if args.all:
        success, message = installer.add_all_components(overwrite=args.overwrite)
        print(message)
        sys.exit(0 if success else 1)

    # Handle add specific components
    if not args.components:
        parser.print_help()
        sys.exit(1)

    success, message = installer.add_components(
        args.components,
        overwrite=args.overwrite,
    )

    print(message)
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
