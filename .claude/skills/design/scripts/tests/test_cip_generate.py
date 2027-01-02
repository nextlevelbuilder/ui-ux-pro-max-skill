"""Offline regression tests for cip/generate.py (no network, stubbed genai)."""

import importlib.util
import sys
import types as pytypes
from pathlib import Path
from unittest import mock

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "cip" / "generate.py"

JPEG = b"\xff\xd8\xff\xe0jpeg-bytes"
PNG = b"\x89PNG\r\n\x1a\npng-bytes"

PROMPT_DATA = {
    "prompt": "business card mockup",
    "deliverable": "Business Card",
    "brand": "Demo",
    "style": "Corporate Minimal",
    "mockup_context": "desk",
}


class _Config:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)


@pytest.fixture
def load_cip(monkeypatch):
    """Return a loader for a fresh cip/generate.py with google.genai stubbed.

    cip/generate.py imports its own `core` module, which shares a name with the
    ui-ux-pro-max search core, so sys.modules and sys.path are restored afterwards.
    """
    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("GEMINI_FLASH_IMAGE_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_PRO_IMAGE_MODEL", raising=False)

    with mock.patch.dict(sys.modules):
        sys.modules.pop("core", None)
        google = pytypes.ModuleType("google")
        genai = pytypes.ModuleType("google.genai")
        types = pytypes.ModuleType("google.genai.types")
        types.GenerateContentConfig = types.ImageConfig = _Config
        genai.Client = mock.MagicMock()
        genai.types = types
        google.genai = genai
        sys.modules.update(
            {"google": google, "google.genai": genai, "google.genai.types": types}
        )

        def load():
            spec = importlib.util.spec_from_file_location("cip_generate_under_test", SCRIPT)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.client = genai.Client.return_value
            return mod

        yield load


@pytest.fixture
def cip(load_cip):
    return load_cip()


def _image_response(mime_type, data):
    part = pytypes.SimpleNamespace(
        inline_data=pytypes.SimpleNamespace(mime_type=mime_type, data=data))
    return pytypes.SimpleNamespace(
        candidates=[pytypes.SimpleNamespace(content=pytypes.SimpleNamespace(parts=[part]))])


def _run_main(cip, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["generate.py", "--brand", "Demo", *args])
    cip.main()


@pytest.mark.parametrize("mime_type, data, extension", [
    ("image/jpeg", JPEG, ".jpg"),
    ("image/png", PNG, ".png"),
    ("image/webp", b"RIFFwebp", ".webp"),
])
def test_mockup_extension_follows_returned_image_type(cip, tmp_path, mime_type, data, extension):
    cip.client.models.generate_content.return_value = _image_response(mime_type, data)
    filepath = cip.generate_with_nano_banana(PROMPT_DATA, tmp_path, model_key="pro")
    assert Path(filepath).suffix == extension
    assert Path(filepath).read_bytes() == data


def test_pro_uses_the_ga_model(cip, tmp_path):
    cip.client.models.generate_content.return_value = _image_response("image/png", PNG)
    cip.generate_with_nano_banana(PROMPT_DATA, tmp_path, model_key="pro")
    assert cip.client.models.generate_content.call_args.kwargs["model"] == "gemini-3-pro-image"


def test_model_ids_can_be_overridden_from_the_environment(load_cip, monkeypatch):
    monkeypatch.setenv("GEMINI_FLASH_IMAGE_MODEL", "flash-next")
    monkeypatch.setenv("GEMINI_PRO_IMAGE_MODEL", "pro-next")
    assert load_cip().MODELS == {"flash": "flash-next", "pro": "pro-next"}


@pytest.mark.parametrize("mode, filename, options", [
    ("RGBA", "logo.png", {}),
    ("P", "logo.png", {}),
    ("P", "logo.gif", {}),
    ("LA", "logo.png", {}),
    ("RGB", "logo.png", {"transparency": (0, 0, 0)}),  # one color marked as transparent
])
def test_transparent_logo_gets_a_white_background(cip, tmp_path, mode, filename, options):
    Image = pytest.importorskip("PIL.Image")
    logo = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    logo.paste((40, 40, 40, 255), (4, 4, 12, 12))
    if filename.endswith(".png"):  # Pillow writes the palette of a GIF itself
        logo = logo.quantize() if mode == "P" else logo.convert(mode)
    logo.save(tmp_path / filename, **options)
    with Image.open(tmp_path / filename) as saved:
        assert saved.mode == mode

    loaded = cip.load_logo_image(tmp_path / filename)
    assert loaded.mode == "RGB"
    assert loaded.getpixel((0, 0)) == (255, 255, 255)
    assert loaded.getpixel((8, 8)) == (40, 40, 40)


@pytest.mark.parametrize("mode", ["RGB", "P", "L"])
def test_opaque_logo_keeps_its_own_background(cip, tmp_path, mode):
    Image = pytest.importorskip("PIL.Image")
    logo = Image.new("RGB", (16, 16), (0, 0, 0))
    logo.paste((255, 255, 255), (4, 4, 12, 12))
    logo.convert(mode).save(tmp_path / "logo.png")

    loaded = cip.load_logo_image(tmp_path / "logo.png")
    assert loaded.mode == "RGB"
    assert loaded.getpixel((0, 0)) == (0, 0, 0)
    assert loaded.getpixel((8, 8)) == (255, 255, 255)


def test_main_exits_1_when_single_deliverable_fails(cip, monkeypatch, tmp_path):
    cip.client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
    with pytest.raises(SystemExit) as raised:
        _run_main(cip, monkeypatch, "--deliverable", "business card", "--no-logo-prompt",
                  "--output", str(tmp_path))
    assert raised.value.code == 1


def test_main_exits_1_when_every_deliverable_in_a_set_fails(cip, monkeypatch, tmp_path):
    cip.client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
    with pytest.raises(SystemExit) as raised:
        _run_main(cip, monkeypatch, "--deliverables", "business card,letterhead",
                  "--no-logo-prompt", "--output", str(tmp_path))
    assert raised.value.code == 1


def test_main_exits_0_when_part_of_a_set_is_generated(cip, monkeypatch, tmp_path):
    cip.client.models.generate_content.side_effect = [
        RuntimeError("429 RESOURCE_EXHAUSTED"),
        _image_response("image/png", PNG),
    ]
    _run_main(cip, monkeypatch, "--deliverables", "business card,letterhead",
              "--no-logo-prompt", "--output", str(tmp_path))
    assert len(list(tmp_path.glob("*.png"))) == 1


def test_main_prompt_only_exits_0(cip, monkeypatch):
    _run_main(cip, monkeypatch, "--deliverable", "business card", "--prompt-only")
    cip.client.models.generate_content.assert_not_called()


def test_parse_deliverables_drops_blanks_and_duplicates(cip):
    assert cip.parse_deliverables("business card,, Business Card ,letterhead,") == [
        "business card", "letterhead",
    ]
    assert cip.parse_deliverables(["", " Business Card ", "business card"]) == ["Business Card"]
    assert cip.parse_deliverables(" , , ") == []


def test_prompt_only_deduplicates_deliverables(cip, monkeypatch, capsys):
    _run_main(cip, monkeypatch, "--prompt-only", "--json",
              "--deliverables", "business card,,Business Card,letterhead")
    import json
    results = json.loads(capsys.readouterr().out)
    assert len(results) == 2
    assert results[0]["deliverable"] == "Business Card"
    assert results[1]["deliverable"]  # "letterhead" resolves to its canonical CSV name


def test_prompt_only_rejects_deliverables_with_no_valid_names(cip, monkeypatch):
    with pytest.raises(SystemExit) as raised:
        _run_main(cip, monkeypatch, "--prompt-only", "--deliverables", " , , ")
    assert raised.value.code == 2


def test_generate_cip_set_normalizes_deliverables(cip):
    with mock.patch.object(cip, "get_cip_brief", return_value={}), \
         mock.patch.object(cip, "build_cip_prompt", return_value=PROMPT_DATA) as build, \
         mock.patch.object(cip, "generate_with_nano_banana", return_value="out.png"):
        results = cip.generate_cip_set(
            "Demo", "technology", deliverables=["business card", "", "Business Card", "letterhead"]
        )
    assert [r["deliverable"] for r in results] == ["business card", "letterhead"]
    assert [call.kwargs["deliverable"] for call in build.call_args_list] == ["business card", "letterhead"]
