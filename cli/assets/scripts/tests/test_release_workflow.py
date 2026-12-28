"""The release workflow installs a changelog preset that its release notes generator can use.

conventional-changelog-conventionalcommits 10 needs conventional-changelog-writer 9, but
release-notes-generator 14, the newest one for Node 22, brings writer 8. Without a fixed
version npx installs the newest preset, and the release stops before anything is published.
"""

import re
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)


class ReleaseWorkflowTests(unittest.TestCase):
    def test_changelog_preset_matches_the_node_version(self):
        workflow = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        node = int(re.search(r"node-version: '?(\d+)", workflow).group(1))
        preset = re.search(r"-p conventional-changelog-conventionalcommits(@(\d+))? ", workflow)
        self.assertIsNotNone(preset)
        if node < 26:  # release-notes-generator 15, which brings writer 9, needs Node 26
            self.assertEqual(preset.group(2), "9")


if __name__ == "__main__":
    unittest.main()
