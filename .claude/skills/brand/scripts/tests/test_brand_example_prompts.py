"""Check the example prompts emitted by the brand context CLI."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest


def test_example_prompts_from_brand_starter():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    scripts = Path(__file__).resolve().parent.parent
    starter = scripts.parent / "templates" / "brand-guidelines-starter.md"
    output = subprocess.check_output(
        [node, scripts / "inject-brand-context.cjs", "--json", starter], encoding="utf-8"
    )
    assert json.loads(output)["imageStyle"]["examplePrompts"] == [
        {"type": "Hero Banner", "prompt": "{Example prompt for hero banners}"},
        {"type": "Social Media Post", "prompt": "{Example prompt for social graphics}"},
    ]
