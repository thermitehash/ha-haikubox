"""Brand images ship with the integration."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
import pytest

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "haikubox"


@pytest.mark.parametrize(
    ("name", "short"),
    [
        ("icon", 256),
        ("icon@2x", 512),
        ("dark_icon", 256),
        ("dark_icon@2x", 512),
        ("logo", 256),
        ("logo@2x", 512),
        ("dark_logo", 256),
        ("dark_logo@2x", 512),
    ],
)
def test_brand_image(name: str, short: int) -> None:
    with Image.open(COMPONENT / "brand" / f"{name}.png") as img:
        assert img.format == "PNG"
        assert img.mode == "RGBA"
        assert min(img.size) == short
        if "icon" in name:
            assert img.size == (short, short)
        assert img.getpixel((0, 0))[3] == 0


def test_versions_agree() -> None:
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    assert (ROOT / "docs" / "releases" / f"v{manifest['version']}.md").is_file()


def test_no_real_serial_in_repo() -> None:
    """Only the fake test serial and the API docs' demo serial may appear."""
    allowed = {"00000000ABC123", "1000000066e59043", "ABCDEF123456"}
    import re

    pattern = re.compile(r"\b[0-9A-Fa-f]{12,16}\b")
    for path in ROOT.rglob("*"):
        if (
            not path.is_file()
            or ".git" in path.parts
            or path.suffix not in {".py", ".md", ".json", ".yml", ".yaml", ".svg"}
        ):
            continue
        for found in pattern.findall(path.read_text(errors="ignore")):
            if any(c.isalpha() for c in found) and any(c.isdigit() for c in found):
                assert found in allowed, f"{path}: {found}"
