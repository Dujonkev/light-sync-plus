"""Extraction de la couleur dominante d'une image (pochette, capture caméra)."""

from __future__ import annotations

import colorsys
import io

from PIL import Image


def dominant_color(data: bytes) -> tuple[tuple[int, int, int], float] | None:
    """Retourne (couleur RVB vive, luminosité moyenne 0-1) ou None.

    On privilégie une couleur saturée et assez présente plutôt que la simple
    moyenne (qui donne souvent du gris/marron sur un film).
    """
    try:
        img = Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:  # noqa: BLE001 - image illisible
        return None

    img.thumbnail((96, 96))
    quant = img.quantize(colors=8, method=Image.Quantize.MEDIANCUT)
    palette = quant.getpalette() or []
    colors = quant.getcolors() or []
    if not colors:
        return None

    total = sum(count for count, _ in colors)
    avg_value = 0.0
    best: tuple[float, tuple[int, int, int]] | None = None

    for count, index in colors:
        r, g, b = palette[index * 3 : index * 3 + 3]
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        avg_value += v * count / total
        if v < 0.12:  # zones noires (bandes de film, fond)
            continue
        score = (count / total) * (0.25 + s) * (0.4 + v)
        if best is None or score > best[0]:
            best = (score, (r, g, b))

    if best is None:
        return (255, 147, 41), avg_value  # tout est sombre : ambre doux

    r, g, b = best[1]
    h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    # Couleur « lumière » : plus saturée, pleine intensité (la luminosité
    # est gérée à part).
    s = min(1.0, s * 1.25)
    r2, g2, b2 = colorsys.hsv_to_rgb(h, s, 1.0)
    return (round(r2 * 255), round(g2 * 255), round(b2 * 255)), avg_value


def color_distance(a: tuple[int, int, int] | None, b: tuple[int, int, int] | None) -> float:
    """Distance euclidienne simple entre deux couleurs."""
    if a is None or b is None:
        return 999.0
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def rgb_to_kelvin(rgb: tuple[int, int, int]) -> int:
    """Approximation chaud/froid pour les ampoules blanches seulement."""
    r, _, b = rgb
    if r > b * 1.6:
        return 2700
    if r > b:
        return 3500
    return 5000
