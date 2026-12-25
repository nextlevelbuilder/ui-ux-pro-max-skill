"""load_env() must only import the keys these scripts actually consume.

The .env files read by load_env() live in shared locations (~/.claude/.env,
~/.claude/skills/.env), so importing every key would leak unrelated secrets
(e.g. cloud credentials) into the environment of a process that talks to
third-party image APIs.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

DESIGN_SCRIPTS = Path(__file__).resolve().parent.parent

RUNNER = """
import importlib.util, json, os, sys, types
for name in ("google", "google.genai", "google.genai.types"):
    sys.modules[name] = types.ModuleType(name)
sys.modules["google"].genai = sys.modules["google.genai"]
sys.modules["google.genai"].types = sys.modules["google.genai.types"]
spec = importlib.util.spec_from_file_location("under_test", sys.argv[1])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
print(json.dumps({
    "allowlist": sorted(mod.ENV_ALLOWLIST),
    "env": {k: os.environ.get(k) for k in sys.argv[2:]},
}))
"""

ALLOWLISTED = (
    "GEMINI_API_KEY",
    "GOOGLE_API_KEY",
    "ATLASCLOUD_API_KEY",
    "MUAPI_API_KEY",
    "UBERLLM_API_KEY",
    "WORLDROUTER_API_KEY",
    "GEMINI_FLASH_IMAGE_MODEL",
    "GEMINI_PRO_IMAGE_MODEL",
    "WORLDROUTER_BASE_URL",
)
UNRELATED = ("AWS_SECRET_ACCESS_KEY", "GITHUB_TOKEN", "OPENAI_API_KEY")


@pytest.mark.parametrize("script", ["logo", "cip", "icon"])
def test_load_env_imports_only_allowlisted_keys(script, tmp_path):
    (tmp_path / ".claude").mkdir()
    env_lines = [f"{key} = value-{key}" for key in ALLOWLISTED]
    env_lines += [f"{key}=leak-{key}" for key in UNRELATED]
    (tmp_path / ".claude" / ".env").write_text("\n".join(env_lines) + "\n", encoding="utf-8")

    env = dict(os.environ)
    env.update({"HOME": str(tmp_path), "USERPROFILE": str(tmp_path), "APPDATA": str(tmp_path)})
    for key in ALLOWLISTED + UNRELATED:
        env.pop(key, None)

    result = subprocess.run(
        [sys.executable, "-c", RUNNER, str(DESIGN_SCRIPTS / script / "generate.py")]
        + list(ALLOWLISTED + UNRELATED),
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env=env,
        cwd=tmp_path,
        encoding="utf-8",
        errors="replace",
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload["allowlist"] == sorted(ALLOWLISTED)
    for key in ALLOWLISTED:
        assert payload["env"][key] == f"value-{key}", (script, key)
    for key in UNRELATED:
        assert payload["env"][key] is None, (script, key)


@pytest.mark.parametrize("script", ["logo", "cip", "icon"])
def test_load_env_does_not_overwrite_existing_environment(script, tmp_path):
    (tmp_path / ".claude").mkdir()
    (tmp_path / ".claude" / ".env").write_text("GEMINI_API_KEY=from-dotenv\n", encoding="utf-8")

    env = dict(os.environ)
    env.update({
        "HOME": str(tmp_path),
        "USERPROFILE": str(tmp_path),
        "APPDATA": str(tmp_path),
        "GEMINI_API_KEY": "from-shell",
    })
    result = subprocess.run(
        [sys.executable, "-c", RUNNER, str(DESIGN_SCRIPTS / script / "generate.py"), "GEMINI_API_KEY"],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        env=env,
        cwd=tmp_path,
        encoding="utf-8",
        errors="replace",
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload["env"]["GEMINI_API_KEY"] == "from-shell"
