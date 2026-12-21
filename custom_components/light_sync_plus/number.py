"""Réglage « Luminosité synchro »."""

from __future__ import annotations

from homeassistant.components.number import NumberMode, RestoreNumber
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
    async_add_entities([SyncBrightness(entry.runtime_data, "luminosite_synchro")])


class SyncBrightness(LightSyncEntity, RestoreNumber):
    """Luminosité utilisée pendant la synchro écran."""

    _attr_native_min_value = 1
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_mode = NumberMode.SLIDER

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_number_data()
        if last and last.native_value is not None:
            self.manager.brightness = int(last.native_value)

    @property
    def native_value(self) -> float:
        return self.manager.brightness

    async def async_set_native_value(self, value: float) -> None:
        await self.manager.async_set_brightness(int(value))
