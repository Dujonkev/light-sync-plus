"""Bouton « Arrêter le réveil »."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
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
    async_add_entities([StopWakeUpButton(entry.runtime_data, "arreter_reveil")])


class StopWakeUpButton(LightSyncEntity, ButtonEntity):
    """Interrompt immédiatement un réveil lumineux en cours."""

    async def async_press(self) -> None:
        await self.manager.async_stop_wake_up()
