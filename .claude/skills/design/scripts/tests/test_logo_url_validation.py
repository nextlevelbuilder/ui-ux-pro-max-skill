"""logo/generate.py must reject obfuscated numeric IPv4 media URLs (SSRF)."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "logo" / "generate.py"


@pytest.fixture(scope="module")
def generate():
    spec = importlib.util.spec_from_file_location("logo_generate_url_validation", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("url", [
    "https://2130706433/image.png",        # decimal 127.0.0.1
    "https://0x7f000001/image.png",        # hex 127.0.0.1
    "https://0177.0.0.1/image.png",        # octal 127.0.0.1
    "https://127.1/image.png",             # shortened 127.0.0.1
    "https://0x7f.1/image.png",            # mixed hex/shortened
    "https://127.0.0.1/image.png",         # plain loopback
    "https://10.0.0.1/image.png",          # private IPv4
    "https://169.254.169.254/latest",      # cloud metadata endpoint
    "https://[::1]/image.png",             # IPv6 loopback
    "https://localhost/image.png",
    "https://api.local/image.png",
    "https://service.internal/image.png",
    "http://example.com/image.png",        # non-HTTPS
])
def test_rejects_unsafe_media_urls(generate, url):
    with pytest.raises(ValueError):
        generate._validate_public_https_url(url)


@pytest.mark.parametrize("url", [
    "https://example.com/image.png",
    "https://123.example.com/image.png",   # numeric label in a public domain
    "https://8.8.8.8/image.png",           # public IPv4 literal
    "https://[2606:4700:4700::1111]/image.png",  # public IPv6 literal
])
def test_accepts_public_media_urls(generate, url):
    generate._validate_public_https_url(url)
