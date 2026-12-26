"""The stack starter's docs must name options the search CLI actually accepts.

Regression for #841: `stack/CLAUDE.md` and `.claude/commands/design-plan.md`
pointed at `--domain web-vitals`, which is not a registered domain, so the
suggested command exits with argparse's usage error. `stack/README.md` also
claimed the audit screenshots 7 viewport tiers while design-audit.mjs defines
6.
"""

import importlib.util
import re
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
STACK = REPO / "stack"
CORE = REPO / "src" / "ui-ux-pro-max" / "scripts" / "core.py"
AUDIT = STACK / "scripts" / "design-audit.mjs"

# `--domain style|color|typography` lists several values in one flag; skip
# placeholders such as `--domain <domain>` and split the rest on | and /.
FLAG_RE = re.compile(r"--(domain|stack)\s+([A-Za-z][A-Za-z0-9_|/-]*)")


def load_core():
    spec = importlib.util.spec_from_file_location("uupm_core_for_stack_docs", CORE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def markdown_files():
    return sorted(STACK.rglob("*.md"))


class StackDocsTest(unittest.TestCase):
    def test_documented_domains_and_stacks_are_registered(self):
        core = load_core()
        valid = {
            "domain": set(core.CSV_CONFIG),
            "stack": set(core.AVAILABLE_STACKS),
        }
        checked = {"domain": 0, "stack": 0}
        invalid = []

        for path in markdown_files():
            text = path.read_text(encoding="utf-8")
            for match in FLAG_RE.finditer(text):
                kind, value = match.group(1), match.group(2)
                for name in re.split(r"[|/]", value):
                    name = name.strip(".,;:")
                    if not name:
                        continue
                    checked[kind] += 1
                    if name not in valid[kind]:
                        line = text.count("\n", 0, match.start()) + 1
                        invalid.append(
                            f"{path.relative_to(REPO)}:{line}: --{kind} {name}"
                        )

        # The docs do exercise --domain, so an empty scan cannot pass.
        self.assertGreater(checked["domain"], 0)
        self.assertEqual(invalid, [], "unknown search options:\n" + "\n".join(invalid))

    def test_audit_viewport_claim_matches_the_script(self):
        source = AUDIT.read_text(encoding="utf-8")
        viewports_block = re.search(
            r"const VIEWPORTS = \[(.*?)\];", source, re.DOTALL
        )
        self.assertIsNotNone(viewports_block, "VIEWPORTS table not found")
        tiers = len(re.findall(r"\bname:\s*'", viewports_block.group(1)))

        readme = (STACK / "README.md").read_text(encoding="utf-8")
        claim = re.search(r"screenshots (\d+) viewport tiers", readme)
        self.assertIsNotNone(claim, "viewport-tier claim not found in stack/README.md")
        self.assertEqual(int(claim.group(1)), tiers)


if __name__ == "__main__":
    unittest.main()
