"""Sélecteur « Ambiance »."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .ambiances import AMBIANCES, NO_AMBIANCE, ambiance_by_name
from .entity import LightSyncEntity


async def async_setup_entry(
    hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([AmbianceSelect(entry.runtime_data, "ambiance")])


class AmbianceSelect(LightSyncEntity, SelectEntity):
    """Applique une ambiance à toute la maison."""

    _attr_icon = "mdi:palette"
    _attr_options = [NO_AMBIANCE, *(a.name for a in AMBIANCES.values())]

    @property
    def current_option(self) -> str:
        key = self.manager.ambiance
        return AMBIANCES[key].name if key in AMBIANCES else NO_AMBIANCE

    async def async_select_option(self, option: str) -> None:
        found = ambiance_by_name(option)
        await self.manager.async_apply_ambiance(found[0] if found else NO_AMBIANCE)
