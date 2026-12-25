"""Tests for Light Sync Plus config flow, options flow, and reconfigure flow."""

from __future__ import annotations

from unittest.mock import AsyncMock

from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.light_sync_plus.const import (
    CONF_CEILING_LIGHTS,
    CONF_LIGHTS,
    CONF_MULTI_COLOR,
    DOMAIN,
)


async def test_user_flow_validates_non_empty_lights_and_creates_entry(hass) -> None:
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    # Submitting with no lights must return validation error
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"name": "Living Room", CONF_LIGHTS: []},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_LIGHTS: "no_lights"}

    # Submitting valid lights + new options creates the entry
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "name": "Living Room",
            CONF_LIGHTS: ["light.lamp_1", "light.ceiling_1"],
            CONF_CEILING_LIGHTS: ["light.ceiling_1"],
            CONF_MULTI_COLOR: True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Living Room"
    assert result["data"][CONF_LIGHTS] == ["light.lamp_1", "light.ceiling_1"]
    assert result["data"][CONF_CEILING_LIGHTS] == ["light.ceiling_1"]
    assert result["data"][CONF_MULTI_COLOR] is True


async def test_options_flow_validates_and_updates(hass) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sync",
        data={CONF_LIGHTS: ["light.lamp_1"]},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "init"

    # Reject empty lights list
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_LIGHTS: []},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_LIGHTS: "no_lights"}

    # Accept updated options
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_LIGHTS: ["light.lamp_1", "light.lamp_2"],
            CONF_CEILING_LIGHTS: ["light.lamp_2"],
            CONF_MULTI_COLOR: True,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_MULTI_COLOR] is True
    assert entry.options[CONF_CEILING_LIGHTS] == ["light.lamp_2"]


async def test_reconfigure_flow_validates_and_updates(hass, monkeypatch) -> None:
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Sync",
        data={CONF_LIGHTS: ["light.lamp_1"]},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_LIGHTS: []},
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {CONF_LIGHTS: "no_lights"}

    reload = AsyncMock(wraps=hass.config_entries.async_reload)
    monkeypatch.setattr(hass.config_entries, "async_reload", reload)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_LIGHTS: ["light.lamp_1", "light.lamp_3"],
            CONF_CEILING_LIGHTS: ["light.lamp_3"],
            CONF_MULTI_COLOR: True,
        },
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert reload.await_count == 1
    assert entry.data[CONF_LIGHTS] == ["light.lamp_1", "light.lamp_3"]
    assert entry.data[CONF_CEILING_LIGHTS] == ["light.lamp_3"]
    assert entry.data[CONF_MULTI_COLOR] is True
