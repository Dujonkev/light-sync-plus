"""Configuration depuis l'interface (Paramètres > Appareils et services)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_AUTO_SYNC,
    DEFAULT_AUTO_SYNC,
    CONF_BRIGHTNESS,
    CONF_INTERVAL,
    CONF_LIGHTS,
    CONF_NATIVE_SYNC,
    CONF_ONLY_ON,
    CONF_SLOW_INTERVAL,
    CONF_SOURCE,
    CONF_THRESHOLD,
    CONF_TRANSITION,
    DEFAULT_BRIGHTNESS,
    DEFAULT_INTERVAL,
    DEFAULT_NAME,
    DEFAULT_NATIVE_SYNC,
    DEFAULT_ONLY_ON,
    DEFAULT_SLOW_INTERVAL,
    DEFAULT_THRESHOLD,
    DEFAULT_TRANSITION,
    DOMAIN,
    RECOMMENDED_LIGHTS,
)

LIGHTS_SELECTOR = selector.EntitySelector(
    selector.EntitySelectorConfig(domain="light", multiple=True)
)
SOURCE_SELECTOR = selector.EntitySelector(
    selector.EntitySelectorConfig(domain=["media_player", "camera", "image", "light"])
)


def _num(min_: float, max_: float, step: float, unit: str) -> selector.NumberSelector:
    return selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=min_,
            max=max_,
            step=step,
            unit_of_measurement=unit,
            mode=selector.NumberSelectorMode.BOX,
        )
    )


def _options_schema(values: dict[str, Any]) -> vol.Schema:
    source = values.get(CONF_SOURCE)
    return vol.Schema(
        {
            vol.Required(CONF_LIGHTS, default=values.get(CONF_LIGHTS, [])): LIGHTS_SELECTOR,
            vol.Optional(CONF_SOURCE, description={"suggested_value": source}): SOURCE_SELECTOR,
            vol.Required(
                CONF_AUTO_SYNC, default=values.get(CONF_AUTO_SYNC, DEFAULT_AUTO_SYNC)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_NATIVE_SYNC, default=values.get(CONF_NATIVE_SYNC, DEFAULT_NATIVE_SYNC)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_ONLY_ON, default=values.get(CONF_ONLY_ON, DEFAULT_ONLY_ON)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_BRIGHTNESS, default=values.get(CONF_BRIGHTNESS, DEFAULT_BRIGHTNESS)
            ): _num(1, 100, 1, "%"),
            vol.Required(CONF_INTERVAL, default=values.get(CONF_INTERVAL, DEFAULT_INTERVAL)): _num(
                1, 60, 1, "s"
            ),
            vol.Required(
                CONF_SLOW_INTERVAL,
                default=values.get(CONF_SLOW_INTERVAL, DEFAULT_SLOW_INTERVAL),
            ): _num(3, 120, 1, "s"),
            vol.Required(
                CONF_TRANSITION, default=values.get(CONF_TRANSITION, DEFAULT_TRANSITION)
            ): _num(0, 10, 0.5, "s"),
            vol.Required(
                CONF_THRESHOLD, default=values.get(CONF_THRESHOLD, DEFAULT_THRESHOLD)
            ): _num(0, 200, 5, ""),
        }
    )


class LightSyncConfigFlow(ConfigFlow, domain=DOMAIN):
    """Assistant de création."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            name = user_input.pop(CONF_NAME, DEFAULT_NAME)
            return self.async_create_entry(title=name, data=user_input)

        existing = [e for e in RECOMMENDED_LIGHTS if self.hass.states.get(e)]
        schema = vol.Schema({vol.Required(CONF_NAME, default=DEFAULT_NAME): str}).extend(
            _options_schema({CONF_LIGHTS: existing}).schema
        )
        return self.async_show_form(step_id="user", data_schema=schema)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LightSyncOptionsFlow()


class LightSyncOptionsFlow(OptionsFlow):
    """Modifier les lumières, la source et les réglages."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        values = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_options_schema(values))
