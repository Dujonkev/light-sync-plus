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
    # Éteint les lumières principales / plafonniers configurés (ou repli neutre).
    turn_off_ceiling: bool = False
    # Conservé vide par défaut pour compatibilité ascendante.
    off_match: list[str] = field(default_factory=list)
    all_off: bool = False


AMBIANCES: dict[str, Ambiance] = {
    "cinema": Ambiance(
        name="Cinéma",
        palette=[(255, 147, 41)],
        brightness=12,
        effects=["Video: Movie", "Screen Ambience"],
        turn_off_ceiling=True,
    ),
    "gaming": Ambiance(
        name="Gaming néon",
        palette=[(255, 0, 200), (0, 200, 255), (140, 0, 255)],
        brightness=75,
        effects=["Video: Game", "Neon Shift", "Aurora"],
        turn_off_ceiling=True,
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
        turn_off_ceiling=True,
    ),
    "noel": Ambiance(
        name="Noël",
        palette=[(255, 20, 20), (0, 200, 60), (255, 170, 60)],
        brightness=70,
        effects=["Scene: Christmas", "Christmas", "Merry Christmas"],
    ),
    "coucher_soleil": Ambiance(
        name="Coucher de soleil",
        palette=[(255, 90, 20), (255, 40, 90), (255, 150, 60)],
        brightness=55,
        effects=["Scene: Sunset", "Sunset", "Sunset Glow"],
    ),
    "ocean": Ambiance(
        name="Océan",
        palette=[(0, 90, 255), (0, 200, 220), (0, 255, 180)],
        brightness=55,
        effects=["Scene: Ocean", "Ocean", "Pacifica"],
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
