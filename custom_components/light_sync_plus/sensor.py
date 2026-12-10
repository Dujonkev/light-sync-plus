"""Capteur « Couleur synchro »."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import LightSyncEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([CurrentColorSensor(entry.runtime_data, "couleur_actuelle")])


class CurrentColorSensor(LightSyncEntity, SensorEntity):
    """Dernière couleur envoyée aux lumières (#RRVVBB)."""

    _attr_icon = "mdi:eyedropper-variant"

    @property
    def native_value(self) -> str | None:
        rgb = self.manager.current_rgb
        return "#{:02X}{:02X}{:02X}".format(*rgb) if rgb else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "rgb_color": list(self.manager.current_rgb) if self.manager.current_rgb else None,
            "source": self.manager.source,
            "derniere_mise_a_jour": self.manager.last_update,
            "nombre_lumieres": len(self.manager.lights),
        }
