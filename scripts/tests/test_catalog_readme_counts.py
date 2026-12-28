"""Every README translation must carry the live catalog counts (#866).

generate-catalog-summary.py's check_readme_counts() guards the provenance
paragraph in README.md and README.zh.md only. All 14 translations carry the
same four numbers, formatted with locale digit separators and scripts, but 12
of them could drift silently when the catalog is refreshed.
"""

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO = next(
    parent for parent in Path(__file__).resolve().parents
    if (parent / "scripts" / "generate-catalog-summary.py").is_file()
)
SPEC = importlib.util.spec_from_file_location(
    "catalog_summary_gate", REPO / "scripts" / "generate-catalog-summary.py"
)
gate = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(gate)


def live_summary():
    return json.loads(
        (REPO / "src/ui-ux-pro-max/data/catalog-summary.json").read_text(encoding="utf-8")
    )


class CatalogReadmeCountsTest(unittest.TestCase):
    def test_all_shipped_readmes_state_the_live_catalog_counts(self):
        summary = live_summary()
        self.assertEqual(len(list(REPO.glob("README*.md"))), 13)
        gate.check_readme_counts(summary)

    def test_locale_digits_and_separators_normalize_to_ascii(self):
        for variant in ("1,934", "1 934", "1.934", "1\u00a0934", "۱٬۹۳۴", "١٬٩٣٤"):
            with self.subTest(variant=variant):
                self.assertEqual(gate.normalize_digits(variant), "1934")

    def test_stale_number_in_a_translation_is_rejected(self):
        summary = live_summary()
        gf = summary["counts"]["googleFonts"]
        exclusions = len(summary["pendingCandidates"])
        icons = summary["counts"]["curatedIcons"]
        phosphor = summary["counts"]["upstreamPhosphorIcons"]

        with tempfile.TemporaryDirectory(dir=REPO, prefix=".catalog-readmes-") as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                f"**{gf:,} approved Google Fonts** **{exclusions} review exclusions** "
                f"**{icons} curated rows** **{phosphor:,}-icon upstream Phosphor manifest**\n",
                encoding="utf-8",
            )
            (root / "README.zh.md").write_text(
                f"**{gf:,} 个已批准的 Google Fonts** **{exclusions} 个待审核的排除项** "
                f"**{icons} 条精选记录** **{phosphor:,}-icon Phosphor upstream manifest**\n",
                encoding="utf-8",
            )
            # Locale-formatted, but the upstream Phosphor count drifted.
            (root / "README.fr.md").write_text(
                f"**{gf:,} Google Fonts** **{exclusions} exclusions** "
                f"**{icons} lignes** **1 400 icônes Phosphor**\n",
                encoding="utf-8",
            )
            original = gate.ROOT
            gate.ROOT = root
            try:
                with self.assertRaises(ValueError) as ctx:
                    gate.check_readme_counts(summary)
                self.assertIn("README.fr.md", str(ctx.exception))
                self.assertIn(str(phosphor), str(ctx.exception))
            finally:
                gate.ROOT = original

    def test_persian_digits_and_multiline_paragraph_pass(self):
        summary = live_summary()
        gf = summary["counts"]["googleFonts"]
        exclusions = len(summary["pendingCandidates"])
        icons = summary["counts"]["curatedIcons"]
        phosphor = summary["counts"]["upstreamPhosphorIcons"]
        to_eastern = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

        with tempfile.TemporaryDirectory(dir=REPO, prefix=".catalog-readmes-") as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                f"**{gf:,} approved Google Fonts** **{exclusions} review exclusions** "
                f"**{icons} curated rows** **{phosphor:,}-icon upstream Phosphor manifest**\n",
                encoding="utf-8",
            )
            (root / "README.zh.md").write_text(
                f"**{gf:,} 个已批准的 Google Fonts** **{exclusions} 个待审核的排除项** "
                f"**{icons} 条精选记录** **{phosphor:,}-icon Phosphor upstream manifest**\n",
                encoding="utf-8",
            )
            (root / "README.fa.md").write_text(
                f"**{str(gf).translate(to_eastern)} فونت**\n"
                f"**{exclusions} مورد**\n"
                f"**{icons} ردیف**\n"
                f"**{str(phosphor).translate(to_eastern)} آیکون**\n",
                encoding="utf-8",
            )
            original = gate.ROOT
            gate.ROOT = root
            try:
                gate.check_readme_counts(summary)
            finally:
                gate.ROOT = original

    def test_missing_provenance_section_is_rejected(self):
        summary = live_summary()
        gf = summary["counts"]["googleFonts"]
        exclusions = len(summary["pendingCandidates"])
        icons = summary["counts"]["curatedIcons"]
        phosphor = summary["counts"]["upstreamPhosphorIcons"]

        with tempfile.TemporaryDirectory(dir=REPO, prefix=".catalog-readmes-") as tmp:
            root = Path(tmp)
            (root / "README.md").write_text(
                f"**{gf:,} approved Google Fonts** **{exclusions} review exclusions** "
                f"**{icons} curated rows** **{phosphor:,}-icon upstream Phosphor manifest**\n",
                encoding="utf-8",
            )
            (root / "README.zh.md").write_text(
                f"**{gf:,} 个已批准的 Google Fonts** **{exclusions} 个待审核的排除项** "
                f"**{icons} 条精选记录** **{phosphor:,}-icon Phosphor upstream manifest**\n",
                encoding="utf-8",
            )
            (root / "README.xx.md").write_text("No catalog provenance paragraph yet.\n", encoding="utf-8")
            original = gate.ROOT
            gate.ROOT = root
            try:
                with self.assertRaises(ValueError) as ctx:
                    gate.check_readme_counts(summary)
                self.assertIn("README.xx.md", str(ctx.exception))
            finally:
                gate.ROOT = original


if __name__ == "__main__":
    unittest.main()
