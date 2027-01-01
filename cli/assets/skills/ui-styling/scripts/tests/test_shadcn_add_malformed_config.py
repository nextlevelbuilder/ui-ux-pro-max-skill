"""Offline regression tests for malformed JSON field types in shadcn_add.py."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("shadcn_add_malformed_under_test", SCRIPTS / "shadcn_add.py")
shadcn_add = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shadcn_add)


@pytest.mark.parametrize("payload", [
    '{"aliases": null}',
    '{"aliases": []}',
    '{"aliases": {"ui": null}}',
    '[]',
    'null',
    '{bad json',
])
def test_get_installed_components_degrades_on_malformed_config(tmp_path, payload):
    (tmp_path / "components.json").write_text(payload, encoding="utf-8")
    installer = shadcn_add.ShadcnInstaller(project_root=tmp_path, dry_run=True)
    assert installer.get_installed_components() == []


@pytest.mark.parametrize("payload", [
    '{"dependencies": null}',
    '{"devDependencies": []}',
    '[]',
    'null',
    '{bad json',
])
def test_get_shadcn_version_uses_fallback_on_malformed_package(tmp_path, payload):
    (tmp_path / "package.json").write_text(payload, encoding="utf-8")
    installer = shadcn_add.ShadcnInstaller(project_root=tmp_path, dry_run=True)
    assert installer._get_shadcn_version() == "2.3.0"


def test_get_installed_components_still_lists_valid_components(tmp_path):
    (tmp_path / "components.json").write_text(
        '{"aliases": {"ui": "@/components/ui"}}', encoding="utf-8"
    )
    ui_dir = tmp_path / "components" / "ui"
    ui_dir.mkdir(parents=True)
    (ui_dir / "button.tsx").write_text("export const Button = () => null;", encoding="utf-8")
    installer = shadcn_add.ShadcnInstaller(project_root=tmp_path, dry_run=True)
    assert installer.get_installed_components() == ["button"]
