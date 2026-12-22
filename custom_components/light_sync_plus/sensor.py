"""Capteurs Light Sync Plus (couleur synchro, température circadienne, progression réveil)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LightSyncConfigEntry
from .entity import LightSyncEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightSyncConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [
            CurrentColorSensor(manager, "couleur_actuelle"),
            CircadianTemperatureSensor(manager, "temperature_circadienne"),
            WakeUpProgressSensor(manager, "progression_reveil"),
        ]
    )


class CurrentColorSensor(LightSyncEntity, SensorEntity):
    """Dernière couleur envoyée aux lumières (#RRVVBB)."""

    @property
    def native_value(self) -> str | None:
        rgb = self.manager.current_rgb
        return "#{:02X}{:02X}{:02X}".format(*rgb) if rgb else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "rgb_color": list(self.manager.current_rgb) if self.manager.current_rgb else None,
            "palette": [list(c) for c in self.manager.current_palette],
            "source": self.manager.source,
            "derniere_mise_a_jour": self.manager.last_update,
            "nombre_lumieres": len(self.manager.lights),
        }


class CircadianTemperatureSensor(LightSyncEntity, SensorEntity):
    """Température de couleur circadienne actuelle (en Kelvin)."""

    _attr_native_unit_of_measurement = "K"
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return self.manager.circadian_kelvin_now


class WakeUpProgressSensor(LightSyncEntity, SensorEntity):
    """Progression du réveil lumineux en cours (en %, None hors réveil)."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT

    @property
    def native_value(self) -> int | None:
        return self.manager.wake_up_progress
