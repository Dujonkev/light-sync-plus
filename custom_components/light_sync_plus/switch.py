"""Interrupteur « Synchro écran »."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import LightSyncEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([ScreenSyncSwitch(entry.runtime_data, "synchro_ecran")])


class ScreenSyncSwitch(LightSyncEntity, SwitchEntity):
    """Active la synchro des lumières avec la TV / le PC."""

    _attr_icon = "mdi:television-ambient-light"

    @property
    def is_on(self) -> bool:
        return self.manager.sync_enabled

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            "source": self.manager.source,
            "lumieres_mode_natif": sorted(self.manager._native_lights),
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_start_sync()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_stop_sync()
