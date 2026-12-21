"""Sélecteur « Ambiance »."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LightSyncConfigEntry
from .ambiances import NO_AMBIANCE, ambiance_by_name
from .entity import LightSyncEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightSyncConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([AmbianceSelect(entry.runtime_data, "ambiance")])


class AmbianceSelect(LightSyncEntity, SelectEntity):
    """Applique une ambiance à toute la maison."""

    @property
    def options(self) -> list[str]:
        return self.manager.ambiance_options

    @property
    def current_option(self) -> str:
        return self.manager.ambiance

    async def async_select_option(self, option: str) -> None:
        if option in self.manager.custom:
            await self.manager.async_apply_ambiance(option)
            return
        found = ambiance_by_name(option)
        await self.manager.async_apply_ambiance(found[0] if found else NO_AMBIANCE)
