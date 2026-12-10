"""Interrupteur « Synchro écran »."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .entity import LightSyncEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    manager = entry.runtime_data
    async_add_entities(
        [
            ScreenSyncSwitch(manager, "synchro_ecran"),
            CircadianSwitch(manager, "lumiere_selon_heure"),
        ]
    )


class ScreenSyncSwitch(LightSyncEntity, SwitchEntity):
    """Active la synchro des lumières avec la TV / le PC."""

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


class CircadianSwitch(LightSyncEntity, SwitchEntity, RestoreEntity):
    """Blanc froid le jour, de plus en plus chaud le soir (lumières allumées)."""

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        if last is not None and last.state == "on":
            await self.manager.async_set_circadian(True)

    @property
    def is_on(self) -> bool:
        return self.manager.circadian

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"temperature_kelvin": self.manager.circadian_kelvin_now}

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.manager.async_set_circadian(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.manager.async_set_circadian(False)
