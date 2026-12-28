"""The agent-guide validator must derive its flag/domain contract from the CLI.

Regression for #868. validate-agent-guide.py hardcoded FLAGS and DOMAINS; when
search.py gained --rtl, --lang, --direction and --ui-direction, valid documented
commands were rejected as having unknown flags. derive them from the CLI instead.
"""

import ast
import importlib.util
import sys
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
SPEC = importlib.util.spec_from_file_location(
    "agent_guide_gate", REPO / "scripts" / "validate-agent-guide.py"
)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)

sys.path.insert(0, str(REPO / "src/ui-ux-pro-max/scripts"))
from core import CSV_CONFIG  # noqa: E402


def search_py_flags():
    tree = ast.parse(gate.SEARCH_SCRIPT.read_text(encoding="utf-8"))
    flags = set()
    for node in ast.walk(tree):
        if (isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "add_argument"):
            for arg in node.args:
                if (isinstance(arg, ast.Constant)
                        and isinstance(arg.value, str)
                        and arg.value.startswith("-")):
                    flags.add(arg.value)
    return flags


class AgentGuideCliContractTest(unittest.TestCase):
    def test_flags_and_domains_match_search_py(self):
        self.assertEqual(gate.FLAGS, search_py_flags())
        self.assertEqual(gate.DOMAINS, set(CSV_CONFIG))
        for flag in ("--rtl", "--lang", "--direction", "--ui-direction"):
            self.assertIn(flag, gate.FLAGS)

    def test_rtl_documented_command_is_accepted(self):
        cmd = (
            'python3 search.py "arabic dashboard preview" --design-system '
            '--rtl --lang ar --direction rtl --ui-direction rtl --tokens css'
        )
        self.assertEqual(gate.validate_commands("guide", cmd), [])

    def test_unknown_flags_domains_and_stacks_still_rejected(self):
        self.assertTrue(any(
            "unknown flags ['--bogus']" in err
            for err in gate.validate_commands("guide", 'python3 search.py "saas" --bogus')
        ))
        self.assertTrue(any(
            "unknown domain 'bogus'" in err
            for err in gate.validate_commands("guide", 'python3 search.py "saas" --domain bogus')
        ))
        self.assertTrue(any(
            "unknown stack 'bogus'" in err
            for err in gate.validate_commands("guide", 'python3 search.py "saas" --stack bogus')
        ))

    def test_persisted_command_still_requires_output_dir(self):
        self.assertTrue(any(
            "lacks --output-dir" in err
            for err in gate.validate_commands(
                "guide", 'python3 search.py "saas" --design-system --persist'
            )
        ))


if __name__ == "__main__":
    unittest.main()
