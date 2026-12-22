"""Pure-Python unit tests for color extraction and built-in ambiances."""

from __future__ import annotations

import importlib.util
import io
from pathlib import Path
import sys

from PIL import Image


def _load_submodule(name: str):
    """Import submodule normally if HA is installed, else load file directly."""
    full_name = f"custom_components.light_sync_plus.{name}"
    try:
        __import__(full_name)
        return sys.modules[full_name]
    except ModuleNotFoundError:
        path = (
            Path(__file__).resolve().parent.parent
            / "custom_components"
            / "light_sync_plus"
            / f"{name}.py"
        )
        spec = importlib.util.spec_from_file_location(f"_lsp_standalone_{name}", path)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module


color = _load_submodule("color")
ambiances = _load_submodule("ambiances")


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def test_dominant_color_prefers_saturated() -> None:
    img = Image.new("RGB", (100, 100), (10, 10, 10))
    for x in range(40):
        for y in range(100):
            img.putpixel((x, y), (200, 30, 30))
    result = color.dominant_color(_png_bytes(img))
    assert result is not None
    rgb, avg_v = result
    assert rgb[0] > 200 and rgb[1] < 60 and rgb[2] < 60
    assert 0.0 < avg_v < 1.0


def test_dominant_color_dark_image_fallback() -> None:
    img = Image.new("RGB", (50, 50), (5, 5, 5))
    result = color.dominant_color(_png_bytes(img))
    assert result is not None
    rgb, _ = result
    assert rgb == (255, 147, 41)


def test_dominant_color_invalid_bytes() -> None:
    assert color.dominant_color(b"not-an-image") is None


def test_dominant_palette_extracts_distinct_colors() -> None:
    img = Image.new("RGB", (90, 60))
    for x in range(90):
        for y in range(60):
            if x < 30:
                img.putpixel((x, y), (230, 20, 20))
            elif x < 60:
                img.putpixel((x, y), (20, 220, 40))
            else:
                img.putpixel((x, y), (20, 40, 230))
    palette = color.dominant_palette(_png_bytes(img), count=3)
    assert len(palette) == 3
    for idx, c1 in enumerate(palette):
        for c2 in palette[idx + 1 :]:
            assert color.color_distance(c1, c2) >= 60.0
    # Verify red, green, and blue channels are each represented
    assert any(r > 200 and g < 80 and b < 80 for r, g, b in palette)
    assert any(g > 200 and r < 80 and b < 80 for r, g, b in palette)
    assert any(b > 200 and r < 80 and g < 80 for r, g, b in palette)


def test_dominant_palette_respects_count_and_deduplicates() -> None:
    solid = Image.new("RGB", (60, 60), (0, 120, 255))
    assert len(color.dominant_palette(_png_bytes(solid), count=3)) == 1
    assert color.dominant_palette(_png_bytes(solid), count=0) == []
    assert color.dominant_palette(b"corrupt", count=3) == []


def test_dominant_palette_dark_fallback() -> None:
    dark = Image.new("RGB", (40, 40), (0, 0, 0))
    assert color.dominant_palette(_png_bytes(dark), count=3) == [(255, 147, 41)]


def test_color_distance_and_kelvin() -> None:
    assert color.color_distance(None, (0, 0, 0)) == 999.0
    assert color.color_distance((0, 0, 0), None) == 999.0
    assert color.color_distance((0, 0, 0), (3, 4, 0)) == 5.0
    assert color.rgb_to_kelvin((255, 100, 50)) == 2700
    assert color.rgb_to_kelvin((150, 100, 120)) == 3500
    assert color.rgb_to_kelvin((50, 100, 255)) == 5000


def test_ambiances_have_no_personal_off_match_and_support_ceiling_flag() -> None:
    forbidden = {"plafond", "guirlande", "signalrgb", "neon", "battletron"}
    for key, amb in ambiances.AMBIANCES.items():
        assert not (set(amb.off_match) & forbidden), f"Personal keyword in {key}"
    assert ambiances.AMBIANCES["cinema"].turn_off_ceiling is True
    assert ambiances.AMBIANCES["gaming"].turn_off_ceiling is True
    assert ambiances.AMBIANCES["nuit"].turn_off_ceiling is True
    assert ambiances.AMBIANCES["detente"].turn_off_ceiling is False
    assert ambiances.ambiance_by_name("cinema")[0] == "cinema"
    assert ambiances.ambiance_by_name("cinéma")[0] == "cinema"
    assert ambiances.ambiance_by_name("unknown_scene") is None
