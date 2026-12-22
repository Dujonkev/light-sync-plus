"""Extraction de la couleur dominante et d'une palette d'une image."""

from __future__ import annotations

import colorsys
import io

from PIL import Image

_DARK_FALLBACK_RGB = (255, 147, 41)
_PALETTE_MIN_DISTANCE = 60.0


def _boost_vivid(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """Rend une couleur plus vive pour le rendu lumineux (pleine intensité)."""
    r, g, b = rgb
    h, s, _v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    s = min(1.0, s * 1.25)
    r2, g2, b2 = colorsys.hsv_to_rgb(h, s, 1.0)
    return (round(r2 * 255), round(g2 * 255), round(b2 * 255))


def _quantize_scored(
    data: bytes, max_colors: int = 8
) -> tuple[list[tuple[float, tuple[int, int, int]]], float] | None:
    """Quantifie l'image en MEDIANCUT et retourne (couleurs scorées décroissantes, luminosité moy.)."""
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # image illisible
        return None

    img.thumbnail((96, 96))
    quant = img.quantize(colors=max_colors, method=Image.Quantize.MEDIANCUT)
    palette = quant.getpalette() or []
    colors = quant.getcolors() or []
    if not colors:
        return None

    total = sum(count for count, _ in colors)
    avg_value = 0.0
    scored: list[tuple[float, tuple[int, int, int]]] = []

    for count, index in colors:
        r, g, b = palette[index * 3 : index * 3 + 3]
        _h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        avg_value += v * count / total
        if v < 0.12:  # zones noires (bandes de film, fond)
            continue
        score = (count / total) * (0.25 + s) * (0.4 + v)
        scored.append((score, (r, g, b)))

    scored.sort(key=lambda item: item[0], reverse=True)
    return scored, avg_value


def dominant_color(data: bytes) -> tuple[tuple[int, int, int], float] | None:
    """Retourne (couleur RVB vive, luminosité moyenne 0-1) ou None.

    On privilégie une couleur saturée et assez présente plutôt que la simple
    moyenne (qui donne souvent du gris/marron sur un film).
    """
    result = _quantize_scored(data, max_colors=8)
    if result is None:
        return None
    scored, avg_value = result
    if not scored:
        return _DARK_FALLBACK_RGB, avg_value  # tout est sombre : ambre doux
    return _boost_vivid(scored[0][1]), avg_value


def dominant_palette(data: bytes, count: int = 3) -> list[tuple[int, int, int]]:
    """Extrait jusqu'à `count` couleurs vives distinctes depuis une image.

    Utilisé par le mode multi-couleurs / zonal pour répartir plusieurs teintes
    d'une même scène sur différentes lumières.
    """
    if count <= 0:
        return []
    result = _quantize_scored(data, max_colors=max(8, count * 4))
    if result is None:
        return []
    scored, _avg_value = result
    if not scored:
        return [_DARK_FALLBACK_RGB]

    selected: list[tuple[int, int, int]] = []
    for _score, raw_rgb in scored:
        vivid = _boost_vivid(raw_rgb)
        if all(color_distance(vivid, existing) >= _PALETTE_MIN_DISTANCE for existing in selected):
            selected.append(vivid)
            if len(selected) >= count:
                break
    return selected or [_boost_vivid(scored[0][1])]


def color_distance(a: tuple[int, int, int] | None, b: tuple[int, int, int] | None) -> float:
    """Distance euclidienne simple entre deux couleurs."""
    if a is None or b is None:
        return 999.0
    return sum((x - y) ** 2 for x, y in zip(a, b, strict=True)) ** 0.5


def rgb_to_kelvin(rgb: tuple[int, int, int]) -> int:
    """Approximation chaud/froid pour les ampoules blanches seulement."""
    r, _, b = rgb
    if r > b * 1.6:
        return 2700
    if r > b:
        return 3500
    return 5000
