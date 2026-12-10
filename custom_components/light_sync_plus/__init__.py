"""Light Sync Plus : synchronise toutes les lumières (écran TV/PC + ambiances)."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.components.light import ATTR_BRIGHTNESS_PCT, ATTR_RGB_COLOR
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
import homeassistant.helpers.config_validation as cv

from .ambiances import AMBIANCES, ambiance_by_name
from .const import (
    ATTR_AMBIANCE,
    DOMAIN,
    PLATFORMS,
    SERVICE_APPLY_AMBIANCE,
    SERVICE_SYNC_COLOR,
    SERVICE_SAVE_AMBIANCE,
    SERVICE_FLASH,
    SERVICE_WAKE,
    SERVICE_DELETE_AMBIANCE,
    ATTR_NAME,
)
from .manager import LightSyncManager

type LightSyncConfigEntry = ConfigEntry[LightSyncManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

SCHEMA_AMBIANCE = vol.Schema({vol.Required(ATTR_AMBIANCE): cv.string})
SCHEMA_COLOR = vol.Schema(
    {
        vol.Required(ATTR_RGB_COLOR): vol.All(
            vol.Coerce(tuple), vol.ExactSequence((cv.byte, cv.byte, cv.byte))
        ),
        vol.Optional(ATTR_BRIGHTNESS_PCT, default=60): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=100)
        ),
    }
)


def _managers(hass: HomeAssistant) -> list[LightSyncManager]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and isinstance(getattr(entry, "runtime_data", None), LightSyncManager)
    ]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Enregistre les services."""

    async def apply_ambiance(call: ServiceCall) -> None:
        name = call.data[ATTR_AMBIANCE]
        managers = _managers(hass)
        if any(name in m.custom for m in managers):
            for manager in managers:
                if name in manager.custom:
                    await manager.async_apply_ambiance(name)
            return
        found = ambiance_by_name(name)
        if found is None:
            raise ServiceValidationError(f"Ambiance inconnue. Choix : {', '.join(AMBIANCES)}")
        for manager in _managers(hass):
            await manager.async_apply_ambiance(found[0])

    async def sync_color(call: ServiceCall) -> None:
        for manager in _managers(hass):
            if manager.sync_enabled:
                await manager.async_stop_sync()
            await manager.async_apply_color(
                tuple(call.data[ATTR_RGB_COLOR]),
                call.data[ATTR_BRIGHTNESS_PCT],
                turn_on_off_lights=True,
            )

    async def save_ambiance(call: ServiceCall) -> None:
        for manager in _managers(hass):
            try:
                await manager.async_save_custom(call.data[ATTR_NAME])
            except ValueError as err:
                raise ServiceValidationError(str(err)) from err

    async def delete_ambiance(call: ServiceCall) -> None:
        results = [await m.async_delete_custom(call.data[ATTR_NAME]) for m in _managers(hass)]
        if not any(results):
            raise ServiceValidationError(f"Ambiance « {call.data[ATTR_NAME]} » introuvable")

    hass.services.async_register(
        DOMAIN,
        SERVICE_SAVE_AMBIANCE,
        save_ambiance,
        schema=vol.Schema({vol.Required(ATTR_NAME): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_DELETE_AMBIANCE,
        delete_ambiance,
        schema=vol.Schema({vol.Required(ATTR_NAME): cv.string}),
    )
    hass.services.async_register(
        DOMAIN, SERVICE_APPLY_AMBIANCE, apply_ambiance, schema=SCHEMA_AMBIANCE
    )
    hass.services.async_register(DOMAIN, SERVICE_SYNC_COLOR, sync_color, schema=SCHEMA_COLOR)

    async def flash(call: ServiceCall) -> None:
        for manager in _managers(hass):
            await manager.async_flash(
                tuple(call.data["couleur"]),
                call.data["clignotements"],
                call.data.get("lumieres"),
            )

    async def wake(call: ServiceCall) -> None:
        managers = _managers(hass)
        if managers:
            hass.async_create_background_task(
                managers[0].async_wake_up(
                    call.data["lumieres"], call.data["duree"], call.data["luminosite"]
                ),
                "light_sync_plus_reveil",
            )

    hass.services.async_register(
        DOMAIN,
        SERVICE_FLASH,
        flash,
        schema=vol.Schema(
            {
                vol.Optional("couleur", default=[255, 0, 0]): vol.All(
                    vol.Coerce(tuple), vol.ExactSequence((cv.byte, cv.byte, cv.byte))
                ),
                vol.Optional("clignotements", default=3): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=10)
                ),
                vol.Optional("lumieres"): cv.entity_ids,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_WAKE,
        wake,
        schema=vol.Schema(
            {
                vol.Required("lumieres"): cv.entity_ids,
                vol.Optional("duree", default=20): vol.All(
                    vol.Coerce(float), vol.Range(min=1, max=120)
                ),
                vol.Optional("luminosite", default=80): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=100)
                ),
            }
        ),
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: LightSyncConfigEntry) -> bool:
    """Crée le gestionnaire et les entités."""
    entry.runtime_data = LightSyncManager(hass, entry)
    await entry.runtime_data.async_setup()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: LightSyncConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: LightSyncConfigEntry) -> bool:
    """Décharge proprement (arrête la synchro)."""
    await entry.runtime_data.async_shutdown()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
