#!/usr/bin/env python3
"""Generate or verify deterministic catalog counts and snapshot hashes."""

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "src/ui-ux-pro-max/data"
OUTPUT = DATA / "catalog-summary.json"


def rows(name):
    with (DATA / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def digest(path):
    # Normalize line endings so the snapshot does not depend on whether the
    # working tree was checked out with LF or CRLF.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def load_json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def checked_date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("verified-at must use YYYY-MM-DD") from exc
    if parsed.year <= 1970 or parsed > date.today():
        raise ValueError(f"verified-at has suspicious date {value!r}")
    return value


def build(verified_at):
    styles = rows("styles.csv")
    stack_paths = sorted((DATA / "stacks").glob("*.csv"))
    licenses = load_json("google-font-licenses.json")
    icons = load_json("phosphor-icons-upstream.json")
    excluded = licenses.get("excludedFamilies", [])
    counts = {
        "styles": {
            "total": len(styles),
            "searchable": sum(row.get("Status") != "deprecated" for row in styles),
            "active": sum(row.get("Status") == "active" for row in styles),
            "supplemental": sum(row.get("Status") == "supplemental" for row in styles),
            "deprecated": sum(row.get("Status") == "deprecated" for row in styles),
        },
        "products": len(rows("products.csv")),
        "palettes": len(rows("colors.csv")),
        "reasoningProfiles": len(rows("ui-reasoning.csv")),
        "fontPairings": len(rows("typography.csv")),
        "googleFonts": len(rows("google-fonts.csv")),
        "curatedIcons": len(rows("icons.csv")),
        "upstreamPhosphorIcons": icons.get("iconCount"),
        "uxGuidelines": len(rows("ux-guidelines.csv")),
        "motionPresets": len(rows("motion.csv")),
        "chartTypes": len(rows("charts.csv")),
        "stacks": len(stack_paths),
        "stackGuidelines": sum(len(rows(f"stacks/{path.name}")) for path in stack_paths),
    }
    return {
        "schemaVersion": 1,
        "verifiedAt": checked_date(verified_at),
        "counts": counts,
        "snapshots": {
            name: {"sha256": digest(DATA / name)}
            for name in (
                "google-fonts.csv", "google-font-licenses.json",
                "icons.csv", "phosphor-icons-upstream.json",
            )
        },
        "promotionPolicy": {
            "changedFamilySetRequiresExplicitApproval": True,
            "relevanceGateRequired": True,
            "unlicensedFamiliesExcluded": True,
        },
        "pendingCandidates": sorted(
            ({"family": item["name"], "reason": item["reason"]} for item in excluded),
            key=lambda item: item["family"].casefold(),
        ),
    }


# Translations format the same numbers with locale-specific separators and
# digit scripts: 1,934 / 1 934 / 1.934 / ۱٬۹۳۴ / ١٬٩٣٤.
EASTERN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
THOUSANDS_SEPARATOR = re.compile(r"(?<=\d)[,.\u066c\u060c\s\u00a0]+(?=\d)")


def normalize_digits(text):
    """Fold locale digit separators and Eastern Arabic/Persian digits to ASCII."""
    return THOUSANDS_SEPARATOR.sub("", text.translate(EASTERN_DIGITS))


def check_readme_counts(summary):
    counts = summary["counts"]
    exclusions = len(summary["pendingCandidates"])
    expected = {
        "README.md": (
            f"**{counts['googleFonts']:,} approved Google Fonts**",
            f"**{exclusions} review exclusions**",
            f"**{counts['curatedIcons']} curated rows**",
            f"**{counts['upstreamPhosphorIcons']:,}-icon upstream Phosphor manifest**",
        ),
        "README.zh.md": (
            f"**{counts['googleFonts']:,} 个已批准的 Google Fonts**",
            f"**{exclusions} 个待审核的排除项**",
            f"**{counts['curatedIcons']} 条精选记录**",
            f"**{counts['upstreamPhosphorIcons']:,}-icon Phosphor upstream manifest**",
        ),
    }
    for name, tokens in expected.items():
        text = (ROOT / name).read_text(encoding="utf-8")
        missing = [token for token in tokens if token not in text]
        if missing:
            raise ValueError(f"{name} catalog counts are stale: {', '.join(missing)}")

    # The same provenance paragraph is translated into every README*.md, with
    # the four live numbers formatted for the locale. Anchor on the Google
    # Fonts count and verify the neighbouring paragraph (which may wrap across
    # several lines) states every current count.
    live_numbers = (
        ("approved Google Fonts count", counts["googleFonts"]),
        ("review exclusions", exclusions),
        ("curated icon rows", counts["curatedIcons"]),
        ("upstream Phosphor icon count", counts["upstreamPhosphorIcons"]),
    )
    for path in sorted(ROOT.glob("README*.md")):
        lines = normalize_digits(path.read_text(encoding="utf-8")).splitlines()
        anchor = re.compile(rf"(?<!\d){counts['googleFonts']}(?!\d)")
        starts = [idx for idx, line in enumerate(lines) if anchor.search(line)]
        if not starts:
            raise ValueError(
                f"{path.name}: catalog provenance section does not state "
                f"the live Google Fonts count ({counts['googleFonts']})"
            )
        segment = "\n".join(lines[starts[0]:starts[0] + 8])
        missing = [
            f"{label} ({value})"
            for label, value in live_numbers
            if not re.search(rf"(?<!\d){value}(?!\d)", segment)
        ]
        if missing:
            raise ValueError(f"{path.name}: catalog counts are stale: {', '.join(missing)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verified-at")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        verified_at = args.verified_at
        if args.check and not verified_at:
            if not OUTPUT.exists():
                raise ValueError("catalog-summary.json is missing")
            verified_at = json.loads(OUTPUT.read_text(encoding="utf-8")).get("verifiedAt")
        if not verified_at:
            raise ValueError("--verified-at is required when generating the summary")
        summary = build(verified_at)
        content = json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding="utf-8") != content:
                raise ValueError("catalog-summary.json is stale; regenerate it")
            check_readme_counts(summary)
        else:
            OUTPUT.write_text(content, encoding="utf-8")
    except (KeyError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"generate-catalog-summary: {exc}", file=sys.stderr)
        return 2
    print("Catalog summary is current." if args.check else "Generated catalog summary.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
