"""Light Sync Plus : synchronise toutes les lumières (écran TV/PC + ambiances)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components.light import ATTR_BRIGHTNESS_PCT, ATTR_RGB_COLOR
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
import homeassistant.helpers.config_validation as cv
from homeassistant.loader import async_get_integration

from .ambiances import AMBIANCES, ambiance_by_name
from .const import (
    ATTR_AMBIANCE,
    ATTR_NAME,
    CARD_JS_FILE,
    CONF_CONFIG_ENTRY_ID,
    DOMAIN,
    FRONTEND_URL,
    PLATFORMS,
    SERVICE_APPLY_AMBIANCE,
    SERVICE_DELETE_AMBIANCE,
    SERVICE_FADE_OUT,
    SERVICE_FLASH,
    SERVICE_SAVE_AMBIANCE,
    SERVICE_STOP_WAKE,
    SERVICE_SYNC_COLOR,
    SERVICE_WAKE,
)
from .manager import LightSyncManager

type LightSyncConfigEntry = ConfigEntry[LightSyncManager]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

_OPT_ENTRY = {vol.Optional(CONF_CONFIG_ENTRY_ID): cv.string}

SCHEMA_AMBIANCE = vol.Schema({vol.Required(ATTR_AMBIANCE): cv.string, **_OPT_ENTRY})
SCHEMA_NAME = vol.Schema({vol.Required(ATTR_NAME): cv.string, **_OPT_ENTRY})
SCHEMA_STOP_WAKE = vol.Schema(_OPT_ENTRY)
SCHEMA_FADE_OUT = vol.Schema(
    {
        vol.Optional("lumieres"): cv.entity_ids,
        vol.Optional("duree", default=15): vol.All(vol.Coerce(float), vol.Range(min=1, max=120)),
        **_OPT_ENTRY,
    }
)
SCHEMA_COLOR = vol.Schema(
    {
        vol.Required(ATTR_RGB_COLOR): vol.All(
            vol.Coerce(tuple), vol.ExactSequence((cv.byte, cv.byte, cv.byte))
        ),
        vol.Optional(ATTR_BRIGHTNESS_PCT, default=60): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=100)
        ),
        **_OPT_ENTRY,
    }
)
SCHEMA_FLASH = vol.Schema(
    {
        vol.Optional("couleur", default=[255, 0, 0]): vol.All(
            vol.Coerce(tuple), vol.ExactSequence((cv.byte, cv.byte, cv.byte))
        ),
        vol.Optional("clignotements", default=3): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=10)
        ),
        vol.Optional("lumieres"): cv.entity_ids,
        **_OPT_ENTRY,
    }
)
SCHEMA_WAKE = vol.Schema(
    {
        vol.Required("lumieres"): cv.entity_ids,
        vol.Optional("duree", default=20): vol.All(vol.Coerce(float), vol.Range(min=1, max=120)),
        vol.Optional("luminosite", default=80): vol.All(vol.Coerce(int), vol.Range(min=1, max=100)),
        **_OPT_ENTRY,
    }
)


def _managers(hass: HomeAssistant) -> list[LightSyncManager]:
    return [
        entry.runtime_data
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.state is ConfigEntryState.LOADED
        and isinstance(getattr(entry, "runtime_data", None), LightSyncManager)
    ]


def _target_managers(hass: HomeAssistant, config_entry_id: str | None) -> list[LightSyncManager]:
    """Résout le ou les gestionnaires ciblés par un appel de service."""
    if config_entry_id:
        entry = hass.config_entries.async_get_entry(config_entry_id)
        if (
            entry is None
            or entry.domain != DOMAIN
            or entry.state is not ConfigEntryState.LOADED
            or not isinstance(getattr(entry, "runtime_data", None), LightSyncManager)
        ):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="entry_not_found",
                translation_placeholders={"entry_id": config_entry_id},
            )
        return [entry.runtime_data]
    managers = _managers(hass)
    if not managers:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_loaded_entries",
        )
    return managers


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Enregistre la carte Lovelace personnalisée si le frontend HTTP est disponible."""
    domain_data: dict[str, Any] = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("frontend_registered"):
        return
    if getattr(hass, "http", None) is None:
        return
    www_dir = Path(__file__).parent / "www"
    if not www_dir.is_dir():
        return
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig
    except ImportError:
        return

    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(www_dir), cache_headers=False)]
    )
    # Le numéro de version force le rechargement de la carte après une mise à jour.
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{FRONTEND_URL}/{CARD_JS_FILE}?v={integration.version}")
    domain_data["frontend_registered"] = True


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Enregistre les services et la carte Lovelace."""
    await _async_register_frontend(hass)

    async def apply_ambiance(call: ServiceCall) -> None:
        name = call.data[ATTR_AMBIANCE]
        managers = _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID))
        if any(name in m.custom for m in managers):
            for manager in managers:
                if name in manager.custom:
                    await manager.async_apply_ambiance(name)
            return
        found = ambiance_by_name(name)
        if found is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_ambiance",
                translation_placeholders={"choices": ", ".join(AMBIANCES)},
            )
        for manager in managers:
            await manager.async_apply_ambiance(found[0])

    async def sync_color(call: ServiceCall) -> None:
        for manager in _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID)):
            if manager.sync_enabled:
                await manager.async_stop_sync()
            await manager.async_apply_color(
                tuple(call.data[ATTR_RGB_COLOR]),
                call.data[ATTR_BRIGHTNESS_PCT],
                turn_on_off_lights=True,
            )

    async def save_ambiance(call: ServiceCall) -> None:
        name = call.data[ATTR_NAME]
        for manager in _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID)):
            try:
                await manager.async_save_custom(name)
            except ValueError as err:
                raise ServiceValidationError(
                    translation_domain=DOMAIN,
                    translation_key="invalid_ambiance_name",
                    translation_placeholders={"name": name},
                ) from err

    async def delete_ambiance(call: ServiceCall) -> None:
        name = call.data[ATTR_NAME]
        managers = _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID))
        results = [await m.async_delete_custom(name) for m in managers]
        if not any(results):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="ambiance_not_found",
                translation_placeholders={"name": name},
            )

    async def flash(call: ServiceCall) -> None:
        for manager in _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID)):
            await manager.async_flash(
                tuple(call.data["couleur"]),
                call.data["clignotements"],
                call.data.get("lumieres"),
            )

    async def wake(call: ServiceCall) -> None:
        managers = _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID))
        await managers[0].async_start_wake_up(
            call.data["lumieres"], call.data["duree"], call.data["luminosite"]
        )

    async def fade_out(call: ServiceCall) -> None:
        managers = _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID))
        lights = call.data.get("lumieres")
        if lights:
            await managers[0].async_start_fade_out(lights, call.data["duree"])
            return
        for manager in managers:
            await manager.async_start_fade_out(None, call.data["duree"])

    async def stop_wake(call: ServiceCall) -> None:
        for manager in _target_managers(hass, call.data.get(CONF_CONFIG_ENTRY_ID)):
            await manager.async_stop_wake_up()

    hass.services.async_register(DOMAIN, SERVICE_SAVE_AMBIANCE, save_ambiance, schema=SCHEMA_NAME)
    hass.services.async_register(
        DOMAIN, SERVICE_DELETE_AMBIANCE, delete_ambiance, schema=SCHEMA_NAME
    )
    hass.services.async_register(
        DOMAIN, SERVICE_APPLY_AMBIANCE, apply_ambiance, schema=SCHEMA_AMBIANCE
    )
    hass.services.async_register(DOMAIN, SERVICE_SYNC_COLOR, sync_color, schema=SCHEMA_COLOR)
    hass.services.async_register(DOMAIN, SERVICE_FLASH, flash, schema=SCHEMA_FLASH)
    hass.services.async_register(DOMAIN, SERVICE_WAKE, wake, schema=SCHEMA_WAKE)
    hass.services.async_register(DOMAIN, SERVICE_FADE_OUT, fade_out, schema=SCHEMA_FADE_OUT)
    hass.services.async_register(DOMAIN, SERVICE_STOP_WAKE, stop_wake, schema=SCHEMA_STOP_WAKE)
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
    """Décharge proprement (arrête la synchro et le réveil)."""
    await entry.runtime_data.async_shutdown()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
