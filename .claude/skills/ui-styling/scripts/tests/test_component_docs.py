"""The shadcn/ui examples must only use what the documented commands install."""

import re
from pathlib import Path

import pytest

SKILL_DIR = Path(__file__).resolve().parents[2]
DOCS = ["SKILL.md", "references/shadcn-components.md", "references/shadcn-accessibility.md"]


@pytest.mark.parametrize("doc", DOCS)
def test_examples_avoid_parts_that_current_shadcn_styles_do_not_ship(doc):
    text = (SKILL_DIR / doc).read_text(encoding="utf-8")
    assert re.findall(r"components/ui/form\b|\buseToast\b|<Form(?:Field|Item)\b", text) == []


def test_quick_start_adds_every_component_the_skill_examples_import():
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    added = re.search(r"npx shadcn@latest add (.+)", text).group(1).split()
    imported = set(re.findall(r'"@/components/ui/([\w-]+)"', text))

    assert {"button", "card"} <= imported
    assert imported <= set(added)
