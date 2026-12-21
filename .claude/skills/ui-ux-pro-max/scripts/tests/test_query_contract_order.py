"""The Query Contract must give one search order for a component bug in a known stack."""
from pathlib import Path

ROOT = next(
    p for p in Path(__file__).resolve().parents
    if (p / "src/ui-ux-pro-max/templates/base/skill-content.md").exists()
)
FILES = [
    ROOT / "src/ui-ux-pro-max/templates/base/skill-content.md",
    ROOT / ".claude" / "skills" / "ui-ux-pro-max" / "SKILL.md",
]
RULE = (
    "For a component bug in a known stack, run the `--domain` search "
    "from item 2 first, then `--stack` for implementation details."
)


def test_component_bug_in_known_stack_runs_domain_first():
    for path in FILES:
        text = path.read_text(encoding="utf-8")
        assert RULE in text, path
        assert "add a separate domain search only for a distinct design concern" not in text, path
