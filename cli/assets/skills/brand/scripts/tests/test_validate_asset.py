"""Regression tests for validate-asset.cjs.

The script defined minimum dimensions per asset type and approval-checklist.md
said it checks them, but it never read an image's size, so an undersized
banner passed. The dimension tests build minimal image headers for each raster
format and assert the reported size and the pass/fail verdict.

The naming tests run the examples from references/asset-organization.md
through the filename check, and check that the filename the script suggests
for a misnamed asset passes it.
"""

import json
import shutil
import struct
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "validate-asset.cjs"


def _png(width, height):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height) + b"\x08\x02\x00\x00\x00"


def _gif(width, height):
    return b"GIF89a" + struct.pack("<HH", width, height) + b"\x00\x00\x00"


def _jpeg(width, height):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof0 = b"\xff\xc0" + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + sof0 + b"\xff\xd9"


def _webp_vp8x(width, height):
    payload = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little") + (height - 1).to_bytes(3, "little")
    chunk = b"VP8X" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def _webp_vp8l(width, height):
    bits = (width - 1) | ((height - 1) << 14)
    payload = b"\x2f" + struct.pack("<I", bits) + b"\x00" * 5
    chunk = b"VP8L" + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def _webp_vp8(width, height):
    payload = b"\x00\x00\x00\x9d\x01\x2a" + struct.pack("<HH", width, height) + b"\x00" * 4
    chunk = b"VP8 " + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def _validate(path: Path) -> tuple[int, dict]:
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    proc = subprocess.run(
        [node, str(SCRIPT), str(path), "--json"],
        cwd=path.parent,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    return proc.returncode, json.loads(proc.stdout)


@pytest.mark.parametrize(
    "ext,build",
    [("png", _png), ("gif", _gif), ("jpg", _jpeg), ("webp", _webp_vp8x), ("webp", _webp_vp8l), ("webp", _webp_vp8)],
)
def test_reads_dimensions_and_rejects_undersized_banner(tmp_path, ext, build):
    small = tmp_path / f"banner_launch_hero_20251209.{ext}"
    small.write_bytes(build(300, 200))
    code, result = _validate(small)
    assert result["checks"]["dimensions"]["dimensions"] == {"width": 300, "height": 200}
    assert "Dimensions 300x200 are below the banner minimum of 600x300" in result["issues"]
    assert code == 1

    large = tmp_path / f"banner_launch_hero_20251210.{ext}"
    large.write_bytes(build(1200, 628))
    _, result = _validate(large)
    assert result["checks"]["dimensions"]["dimensions"] == {"width": 1200, "height": 628}
    assert not any(issue.startswith("Dimensions") for issue in result["issues"])


def test_unknown_type_uses_default_minimum_and_unreadable_header_warns(tmp_path):
    asset = tmp_path / "poster_launch_hero_20251209.png"
    asset.write_bytes(_png(90, 400))
    _, result = _validate(asset)
    assert "Dimensions 90x400 are below the default minimum of 100x100" in result["issues"]

    broken = tmp_path / "banner_launch_hero_20251209.jpg"
    broken.write_bytes(b"not an image")
    _, result = _validate(broken)
    assert result["checks"]["dimensions"]["dimensions"] is None
    assert "Could not read image dimensions from the .jpg header" in result["warnings"]


def _jpeg_with_fill_and_standalone_markers(width, height, *, prefix=b"", sof_marker=0xC0):
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    sof = bytes([0xFF, sof_marker]) + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00"
    return b"\xff\xd8" + app0 + prefix + sof + b"\xff\xd9"


@pytest.mark.parametrize(
    "prefix,sof_marker",
    [
        # ITU-T T.81 B.1.1.2 allows 0xFF fill bytes before any marker.
        (b"\xff\xff", 0xC0),
        # Standalone markers (TEM 0x01, RST0 0xD0) carry no 2-byte length field.
        (b"\xff\x01\xff\xd0", 0xC2),
        # DHT (0xC4) precedes progressive SOF2 (0xC2) with a fill byte in between.
        (b"\xff\xc4" + struct.pack(">H", 4) + b"\x00\x00\xff", 0xC2),
    ],
)
def test_jpeg_fill_bytes_and_standalone_markers_reject_undersized_banner(tmp_path, prefix, sof_marker):
    small = tmp_path / "banner_launch_hero_20251209.jpg"
    small.write_bytes(_jpeg_with_fill_and_standalone_markers(300, 200, prefix=prefix, sof_marker=sof_marker))
    code, result = _validate(small)
    assert result["checks"]["dimensions"]["dimensions"] == {"width": 300, "height": 200}
    assert "Dimensions 300x200 are below the banner minimum of 600x300" in result["issues"]
    assert code == 1

    large = tmp_path / "banner_launch_hero_20251210.jpg"
    large.write_bytes(_jpeg_with_fill_and_standalone_markers(1200, 628, prefix=prefix, sof_marker=sof_marker))
    _, result = _validate(large)
    assert result["checks"]["dimensions"]["dimensions"] == {"width": 1200, "height": 628}
    assert not any(issue.startswith("Dimensions") for issue in result["issues"])


@pytest.mark.parametrize(
    "payload",
    [
        b"\xff\xd8\xff\xe0\x00\x00\xff\xc0" + struct.pack(">HBHHB", 11, 8, 200, 300, 1) + b"\x01\x11\x00",
        b"\xff\xd8\xff\xe0\x00\x01\xff\xd9",
        b"\xff\xd8\xff\xc0\x00\x05\x08\x00\xc8",
        b"\xff\xd8\xff\xda\x00\x02\xff\xc0" + struct.pack(">HBHHB", 11, 8, 200, 300, 1) + b"\x01\x11\x00",
        b"\xff\xd8\xff\xff",
    ],
)
def test_malformed_jpeg_segments_warn_without_crashing(tmp_path, payload):
    asset = tmp_path / "banner_launch_hero_20251209.jpg"
    asset.write_bytes(payload)
    _, result = _validate(asset)
    assert result["checks"]["dimensions"]["dimensions"] is None
    assert "Could not read image dimensions from the .jpg header" in result["warnings"]


@pytest.mark.parametrize("separator", ["/", "\\"])
def test_manifest_entry_matches_regardless_of_path_separator(tmp_path, separator):
    # The documented manifest lists paths with "/", but path.relative() returns
    # "\" on Windows, so a registered asset was reported as missing there.
    name = "banner_launch_hero_20251209.png"
    (tmp_path / "assets" / "banners").mkdir(parents=True)
    asset = tmp_path / "assets" / "banners" / name
    asset.write_bytes(_png(1200, 628))
    (tmp_path / ".assets").mkdir()
    entry = separator.join(["assets", "banners", name])
    (tmp_path / ".assets" / "manifest.json").write_text(
        json.dumps({"assets": [{"path": entry}]}), encoding="utf-8"
    )

    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    proc = subprocess.run(
        [node, str(SCRIPT), "assets/banners/" + name, "--json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    result = json.loads(proc.stdout)
    assert result["checks"]["manifest"]["registered"] is True
    assert "Asset not registered in manifest.json" not in result["warnings"]


def test_manifest_entry_without_string_path_is_not_a_match(tmp_path):
    # An entry with no "path" must not match a file literally named "undefined".
    (tmp_path / "undefined").write_bytes(b"x")
    (tmp_path / ".assets").mkdir()
    (tmp_path / ".assets" / "manifest.json").write_text(
        json.dumps({"assets": [{"id": 1}, {"path": None}, {"path": 7}]}), encoding="utf-8"
    )
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    proc = subprocess.run(
        [node, str(SCRIPT), "undefined", "--json"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert json.loads(proc.stdout)["checks"]["manifest"]["registered"] is False


# The examples in references/asset-organization.md, which the naming check must accept.
NAMING_GUIDE_EXAMPLES = [
    "banner_claude-launch_hero-image_20251209_16-9.png",
    "logo_brand-refresh_horizontal-full-color_20251209.svg",
    "design_holiday-campaign_email-hero_20251209_dark-mode.psd",
    "video_product-demo_feature-walkthrough_20251209.mp4",
    "infographic_evergreen_pricing-comparison_20251209.png",
]


@pytest.mark.parametrize("name", NAMING_GUIDE_EXAMPLES)
def test_naming_guide_examples_pass_the_filename_check(tmp_path, name):
    asset = tmp_path / name
    asset.write_bytes(b"x")
    _, result = _validate(asset)
    assert result["checks"]["filename"]["issues"] == []


def _suggested(result):
    prefix = "Suggested filename: "
    found = [s[len(prefix):] for s in result["suggestions"] if s.startswith(prefix)]
    return found[0] if found else None


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Banner_Claude Launch_Hero Image_20251209_Dark Mode.png", "banner_claude-launch_hero-image_20251209_dark-mode.png"),
        ("logo_Brand-Refresh_horizontal_20251209_dark.svg", "logo_brand-refresh_horizontal_20251209_dark.svg"),
        ("banner_caf\u00e9-launch_hero_20251209.PNG", "banner_cafe-launch_hero_20251209.png"),
        ("banner_launch_hero_2025-12-09.png", "banner_launch_hero_20251209.png"),
        ("banner_launch_hero_20251209_dark_mobile.png", "banner_launch_hero_20251209_dark-mobile.png"),
        ("banner__hero_20251209.png", "banner_evergreen_hero_20251209.png"),
        ("banner_launch_hero_image_20251209.png", "banner_launch_hero-image_20251209.png"),
        ("banner_launch_hero_2025.12.09.png", "banner_launch_hero_20251209.png"),
    ],
)
def test_suggested_filename_passes_the_check(tmp_path, name, expected):
    asset = tmp_path / "original" / name
    asset.parent.mkdir()
    asset.write_bytes(b"x")
    _, result = _validate(asset)
    assert _suggested(result) == expected

    renamed = tmp_path / expected
    renamed.write_bytes(b"x")
    _, again = _validate(renamed)
    assert again["checks"]["filename"]["issues"] == []


def test_suggested_filename_uses_today_when_the_name_has_no_date(tmp_path):
    asset = tmp_path / "original" / "banner_launch_hero_final.png"
    asset.parent.mkdir()
    asset.write_bytes(b"x")
    before = datetime.now(timezone.utc).strftime("%Y%m%d")
    _, result = _validate(asset)
    after = datetime.now(timezone.utc).strftime("%Y%m%d")
    suggested = _suggested(result)
    assert suggested in {f"banner_launch_hero-final_{before}.png", f"banner_launch_hero-final_{after}.png"}

    renamed = tmp_path / suggested
    renamed.write_bytes(b"x")
    _, again = _validate(renamed)
    assert again["checks"]["filename"]["issues"] == []
