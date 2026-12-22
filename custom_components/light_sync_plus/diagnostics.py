"""Diagnostics Light Sync Plus."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from . import LightSyncConfigEntry


def _light(hass: HomeAssistant, entity_id: str) -> dict[str, Any]:
    state = hass.states.get(entity_id)
    if state is None:
        return {"entity_id": entity_id, "available": False}
    return {
        "entity_id": entity_id,
        "available": state.state not in ("unavailable", "unknown"),
        "state": state.state,
        "supported_color_modes": state.attributes.get("supported_color_modes"),
        "has_effects": bool(state.attributes.get("effect_list")),
    }


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LightSyncConfigEntry
) -> dict[str, Any]:
    """Diagnostics de l'entrée.

    L'adresse de l'image source (entity_picture) n'est jamais incluse :
    elle contient un jeton d'accès.
    """
    manager = entry.runtime_data
    source = manager.source
    source_state = hass.states.get(source) if source else None
    return {
        "entry": {
            "title": entry.title,
            "data": dict(entry.data),
            "options": dict(entry.options),
        },
        "status": {
            "sync_enabled": manager.sync_enabled,
            "ambiance": manager.ambiance,
            "brightness": manager.brightness,
            "current_rgb": manager.current_rgb,
            "current_palette": manager.current_palette,
            "multi_color_mode": manager.multi_color_mode,
            "ceiling_lights": manager.ceiling_lights,
            "native_lights": sorted(manager.native_lights),
            "last_update": manager.last_update.isoformat() if manager.last_update else None,
            "circadian": manager.circadian,
            "circadian_kelvin_now": manager.circadian_kelvin_now,
            "alerting": manager.alerting,
            "wake_up_active": manager.wake_up_active,
            "wake_up_progress": manager.wake_up_progress,
            "custom_ambiances": sorted(manager.custom),
        },
        "source": {
            "entity_id": source,
            "state": source_state.state if source_state else None,
            "has_picture": bool(source_state and source_state.attributes.get("entity_picture")),
        },
        "lights": [_light(hass, entity_id) for entity_id in manager.lights],
    }
