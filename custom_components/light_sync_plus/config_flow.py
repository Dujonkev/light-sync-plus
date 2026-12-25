"""Configuration depuis l'interface (Paramètres > Appareils et services)."""

from __future__ import annotations

from collections.abc import Mapping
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
    CONF_BRIGHTNESS,
    CONF_CEILING_LIGHTS,
    CONF_INTERVAL,
    CONF_LIGHTS,
    CONF_MULTI_COLOR,
    CONF_NATIVE_SYNC,
    CONF_ONLY_ON,
    CONF_SLOW_INTERVAL,
    CONF_SOURCE,
    CONF_THRESHOLD,
    CONF_TRANSITION,
    DEFAULT_AUTO_SYNC,
    DEFAULT_BRIGHTNESS,
    DEFAULT_INTERVAL,
    DEFAULT_MULTI_COLOR,
    DEFAULT_NAME,
    DEFAULT_NATIVE_SYNC,
    DEFAULT_ONLY_ON,
    DEFAULT_SLOW_INTERVAL,
    DEFAULT_THRESHOLD,
    DEFAULT_TRANSITION,
    DOMAIN,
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
            vol.Optional(
                CONF_CEILING_LIGHTS, default=values.get(CONF_CEILING_LIGHTS, [])
            ): LIGHTS_SELECTOR,
            vol.Optional(CONF_SOURCE, description={"suggested_value": source}): SOURCE_SELECTOR,
            vol.Required(
                CONF_AUTO_SYNC, default=values.get(CONF_AUTO_SYNC, DEFAULT_AUTO_SYNC)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_NATIVE_SYNC, default=values.get(CONF_NATIVE_SYNC, DEFAULT_NATIVE_SYNC)
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_MULTI_COLOR, default=values.get(CONF_MULTI_COLOR, DEFAULT_MULTI_COLOR)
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
    """Assistant de création et de reconfiguration."""

    VERSION = 1

    @callback
    def _async_save_and_abort(
        self,
        entry: ConfigEntry,
        reason: str = "reconfigure_successful",
        *,
        data_updates: Mapping[str, Any] | None = None,
        **changes: Any,
    ) -> ConfigFlowResult:
        """Enregistre les réglages, recharge une seule fois et termine.

        L'écouteur de mise à jour recharge déjà l'intégration : on ne le fait nous-mêmes
        que s'il n'est pas là (entrée en erreur) ou si rien n'a changé.
        """
        if data_updates is not None:
            changes["data"] = {**entry.data, **data_updates}
        listening = bool(entry.update_listeners)
        changed = self.hass.config_entries.async_update_entry(entry, **changes)
        if not (changed and listening):
            self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason=reason)

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_LIGHTS):
                errors[CONF_LIGHTS] = "no_lights"
            else:
                name = user_input.pop(CONF_NAME, DEFAULT_NAME)
                return self.async_create_entry(title=name, data=user_input)

        values = user_input or {CONF_LIGHTS: []}
        name_default = values.get(CONF_NAME, DEFAULT_NAME)
        schema = vol.Schema({vol.Required(CONF_NAME, default=name_default): str}).extend(
            _options_schema(values).schema
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        reconfigure_entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_LIGHTS):
                errors[CONF_LIGHTS] = "no_lights"
            else:
                return self._async_save_and_abort(
                    reconfigure_entry,
                    data_updates=user_input,
                    options={},
                )

        values = user_input or {**reconfigure_entry.data, **reconfigure_entry.options}
        return self.async_show_form(
            step_id="reconfigure", data_schema=_options_schema(values), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LightSyncOptionsFlow()


class LightSyncOptionsFlow(OptionsFlow):
    """Modifier les lumières, la source et les réglages."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_LIGHTS):
                errors[CONF_LIGHTS] = "no_lights"
            else:
                return self.async_create_entry(data=user_input)

        values = user_input or {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init", data_schema=_options_schema(values), errors=errors
        )
