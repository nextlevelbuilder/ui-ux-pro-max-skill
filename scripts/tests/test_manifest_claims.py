"""Plugin/skill manifests must advertise the live catalog and every platform.

Regression for #853. `skill.json` still said "22 tech stacks" and listed only
20 of the 26 platforms the CLI can install for, `.claude-plugin/marketplace.json`
said "22 stack guidelines" and its plugin description named 17 stacks, and
`.claude-plugin/plugin.json` wrote "WinUI" instead of "WinUI 3".
"""

import csv
import json
import re
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
DATA = REPO / "src" / "ui-ux-pro-max" / "data"
PLATFORMS = REPO / "src" / "ui-ux-pro-max" / "templates" / "platforms"

# The labels the manifests use for every stack CSV in data/stacks/.
STACK_LABELS = (
    "React", "Next.js", "Vue", "Nuxt.js", "Nuxt UI", "Svelte", "Astro",
    "SwiftUI", "React Native", "Flutter", "Tailwind", "shadcn/ui",
    "Jetpack Compose", "Angular", "Laravel", "JavaFX", "WPF", "WinUI 3",
    "Avalonia", "Uno Platform", "UWP", "Three.js", "PySide6/Qt", "Streamlit",
)
STACK_COUNT_RE = re.compile(r"(\d+) (?:tech )?stacks?\b")


def read_json(relative_path):
    return json.loads((REPO / relative_path).read_text(encoding="utf-8"))


def row_count(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def stack_count():
    return len(list((DATA / "stacks").glob("*.csv")))


def manifest_descriptions():
    skill = read_json("skill.json")
    marketplace = read_json(".claude-plugin/marketplace.json")
    plugin = read_json(".claude-plugin/plugin.json")
    return {
        "skill.json": skill["description"],
        ".claude-plugin/marketplace.json metadata": marketplace["metadata"]["description"],
        ".claude-plugin/marketplace.json plugin": marketplace["plugins"][0]["description"],
        ".claude-plugin/plugin.json": plugin["description"],
    }


# Descriptions that state catalog counts. The marketplace plugin entry only
# enumerates stack names, so it is checked by test_plugin_descriptions_list_every_stack.
COUNTED_MANIFESTS = (
    "skill.json",
    ".claude-plugin/marketplace.json metadata",
    ".claude-plugin/plugin.json",
)
LISTED_MANIFESTS = (
    ".claude-plugin/marketplace.json plugin",
    ".claude-plugin/plugin.json",
)


class ManifestClaimsTest(unittest.TestCase):
    def test_stack_labels_cover_every_stack_csv(self):
        self.assertEqual(len(STACK_LABELS), stack_count())

    def test_every_description_states_the_live_stack_count(self):
        live = stack_count()
        descriptions = manifest_descriptions()
        for label in COUNTED_MANIFESTS:
            description = descriptions[label]
            with self.subTest(manifest=label):
                match = STACK_COUNT_RE.search(description)
                self.assertIsNotNone(match, f"no stack count in: {description}")
                self.assertEqual(int(match.group(1)), live, description)

    def test_plugin_descriptions_list_every_stack(self):
        descriptions = manifest_descriptions()
        for label in LISTED_MANIFESTS:
            with self.subTest(manifest=label):
                for stack in STACK_LABELS:
                    self.assertIn(stack, descriptions[label])

    def test_descriptions_match_live_catalog_counts(self):
        with (DATA / "styles.csv").open(encoding="utf-8", newline="") as handle:
            searchable_styles = sum(
                1 for row in csv.DictReader(handle) if row["Status"] != "deprecated"
            )
        live = {
            "styles": searchable_styles,
            "palettes": row_count("colors.csv"),
            "font pairings": row_count("typography.csv"),
            "charts": row_count("charts.csv"),
        }
        patterns = {
            "styles": r"(\d+) (?:UI )?styles\b",
            "palettes": r"(\d+) (?:color )?palettes\b",
            "font pairings": r"(\d+) font pairings\b",
            "charts": r"(\d+) charts?\b",
        }
        descriptions = manifest_descriptions()
        for label in COUNTED_MANIFESTS:
            description = descriptions[label]
            for field, pattern in patterns.items():
                with self.subTest(manifest=label, field=field):
                    match = re.search(pattern, description)
                    self.assertIsNotNone(match, f"no {field} count in: {description}")
                    self.assertEqual(int(match.group(1)), live[field], description)

    def test_skill_platforms_list_every_platform_config(self):
        platforms = read_json("skill.json")["platforms"]
        configs = {
            json.loads(path.read_text(encoding="utf-8"))["platform"]
            for path in PLATFORMS.glob("*.json")
        }
        self.assertEqual(len(platforms), len(set(platforms)), "duplicate platform")
        self.assertEqual(set(platforms), configs)
