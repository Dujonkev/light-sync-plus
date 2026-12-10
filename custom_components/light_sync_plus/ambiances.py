"""Ambiances communes à toute la maison."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Ambiance:
    """Description d'une ambiance."""

    name: str
    palette: list[tuple[int, int, int]] = field(default_factory=list)
    brightness: int = 60
    kelvin: int | None = None
    # Effets essayés dans l'ordre sur les lumières qui les proposent
    # (Govee, SignalRGB, WLED, Hue…). Les autres prennent la palette.
    effects: list[str] = field(default_factory=list)
    # Les lumières dont l'entity_id contient un de ces mots sont éteintes.
    off_match: list[str] = field(default_factory=list)
    all_off: bool = False


AMBIANCES: dict[str, Ambiance] = {
    "cinema": Ambiance(
        name="Cinéma",
        palette=[(255, 147, 41)],
        brightness=12,
        effects=["Video: Movie", "Screen Ambience"],
        off_match=["plafond"],
    ),
    "gaming": Ambiance(
        name="Gaming néon",
        palette=[(255, 0, 200), (0, 200, 255), (140, 0, 255)],
        brightness=75,
        effects=["Video: Game", "Neon Shift", "Aurora"],
        off_match=["plafond"],
    ),
    "neon": Ambiance(
        name="Néon",
        palette=[(255, 0, 255), (0, 255, 255)],
        brightness=80,
        effects=["Neon Sunset Wave", "Pacifica"],
    ),
    "aurore": Ambiance(
        name="Aurore boréale",
        palette=[(0, 255, 150), (0, 120, 255), (120, 0, 255)],
        brightness=60,
        effects=["Scene: Aurora-A", "Aurora", "Borealis"],
    ),
    "fete": Ambiance(
        name="Soirée",
        palette=[(255, 60, 0), (255, 0, 90), (255, 140, 0), (180, 0, 255)],
        brightness=85,
        effects=["Scene: Party-A", "Rainbow", "Fireworks"],
    ),
    "musique": Ambiance(
        name="Musique",
        palette=[(255, 0, 120), (0, 160, 255), (255, 200, 0), (120, 0, 255)],
        brightness=80,
        effects=["Audio Spectrum", "Scene: Dance Party-A", "Colorloop"],
    ),
    "detente": Ambiance(
        name="Détente",
        palette=[(255, 170, 90)],
        brightness=40,
        kelvin=2700,
        effects=["Scene: Candlelight", "Candle", "Fireplace"],
    ),
    "lecture": Ambiance(
        name="Lecture",
        brightness=90,
        kelvin=4000,
        effects=["Scene: Reading"],
    ),
    "nuit": Ambiance(
        name="Nuit",
        palette=[(255, 80, 0)],
        brightness=5,
        effects=["Scene: Sleep-A"],
        off_match=["plafond", "guirlande", "signalrgb", "neon", "battletron"],
    ),
    "eteint": Ambiance(name="Tout éteindre", all_off=True),
}

NO_AMBIANCE = "aucune"


def ambiance_by_name(name: str) -> tuple[str, Ambiance] | None:
    """Retrouve une ambiance par sa clé ou son nom affiché."""
    if name in AMBIANCES:
        return name, AMBIANCES[name]
    for key, amb in AMBIANCES.items():
        if amb.name.lower() == name.lower():
            return key, amb
    return None
