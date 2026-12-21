"""Diagnostics : état utile, sans adresse d'image."""

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.light_sync_plus.const import DOMAIN
from custom_components.light_sync_plus.diagnostics import async_get_config_entry_diagnostics


async def test_diagnostics_without_picture_url(hass):
    hass.states.async_set("light.hue", "on", {"supported_color_modes": ["xy"]})
    hass.states.async_set(
        "media_player.tv",
        "playing",
        {"entity_picture": "/api/media_player_proxy/tv?token=secret123"},
    )
    entry = MockConfigEntry(
        domain=DOMAIN, title="Synchro", data={"lights": ["light.hue"], "source": "media_player.tv"}
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    diag = await async_get_config_entry_diagnostics(hass, entry)

    assert diag["lights"][0]["entity_id"] == "light.hue"
    assert diag["source"]["has_picture"] is True
    assert diag["status"]["multi_color_mode"] is False
    assert diag["status"]["wake_up_active"] is False
    assert "secret123" not in str(diag)
