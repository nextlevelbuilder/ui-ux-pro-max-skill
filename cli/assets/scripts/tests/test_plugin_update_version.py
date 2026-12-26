"""The Claude Code plugin has no fixed version, so installed copies follow main.

Claude Code compares versions to decide whether an installed plugin is up to date. A
"version" in plugin.json, or in the plugin's marketplace.json entry, therefore keeps
every user on the cached copy until somebody edits it. Without one, the commit is the
version: https://code.claude.com/docs/en/plugins/loading#versions-and-updates
"""

import json
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)


def read(path):
    return (REPO / path).read_text(encoding="utf-8")


class PluginUpdateVersionTests(unittest.TestCase):
    def test_plugin_manifest_has_no_version(self):
        self.assertNotIn("version", json.loads(read(".claude-plugin/plugin.json")))

    def test_marketplace_entries_have_no_version(self):
        for plugin in json.loads(read(".claude-plugin/marketplace.json"))["plugins"]:
            with self.subTest(plugin=plugin["name"]):
                self.assertNotIn("version", plugin)

    def test_release_workflow_does_not_write_a_plugin_version(self):
        workflow = read(".github/workflows/bump-versions.yml")
        self.assertNotIn("plugin.json", workflow)
        self.assertNotIn(".plugins[", workflow)

    def test_release_version_stays_in_the_catalog_metadata(self):
        marketplace = json.loads(read(".claude-plugin/marketplace.json"))
        self.assertEqual(marketplace["metadata"]["version"], json.loads(read("skill.json"))["version"])
        self.assertIn(".metadata.version = $v", read(".github/workflows/bump-versions.yml"))


if __name__ == "__main__":
    unittest.main()
