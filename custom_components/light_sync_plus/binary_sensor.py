"""Capteur binaire « Réveil actif »."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
    async_add_entities([WakeUpActiveBinarySensor(entry.runtime_data, "reveil_actif")])


class WakeUpActiveBinarySensor(LightSyncEntity, BinarySensorEntity):
    """Indique si un réveil lumineux est en cours."""

    _attr_device_class = BinarySensorDeviceClass.RUNNING

    @property
    def is_on(self) -> bool:
        return self.manager.wake_up_active
