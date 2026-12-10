"""Cœur de Light Sync Plus : synchro écran + ambiances."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
import time
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS_PCT,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_EFFECT_LIST,
    ATTR_RGB_COLOR,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    ATTR_COLOR_MODE,
    ATTR_BRIGHTNESS,
    ColorMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.network import NoURLAvailableError, get_url
from homeassistant.helpers.storage import Store
from homeassistant.util import color as color_util
import homeassistant.util.dt as dt_util

from .ambiances import AMBIANCES, NO_AMBIANCE, Ambiance
from .color import color_distance, dominant_color, rgb_to_kelvin
from .const import (
    AUTO_START_STATES,
    AUTO_STOP_STATES,
    CONF_AUTO_SYNC,
    DEFAULT_AUTO_SYNC,
    DOMAIN,
    STORAGE_VERSION,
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
    DEFAULT_NATIVE_SYNC,
    DEFAULT_ONLY_ON,
    DEFAULT_SLOW_INTERVAL,
    DEFAULT_THRESHOLD,
    DEFAULT_TRANSITION,
    NATIVE_SCREEN_EFFECTS,
    SIGNAL_UPDATE,
    SLOW_PLATFORMS,
)

_LOGGER = logging.getLogger(__name__)

COLOR_MODES_RGB = {
    ColorMode.RGB,
    ColorMode.RGBW,
    ColorMode.RGBWW,
    ColorMode.HS,
    ColorMode.XY,
}


class LightSyncManager:
    """Gère la synchronisation de toutes les lumières d'une entrée."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.sync_enabled = False
        self.ambiance: str = NO_AMBIANCE
        self.current_rgb: tuple[int, int, int] | None = None
        self.last_update: datetime | None = None
        self.brightness: int = self._opt(CONF_BRIGHTNESS, DEFAULT_BRIGHTNESS)
        self._last_sent: dict[str, float] = {}
        self._native_lights: set[str] = set()
        self._last_picture: str | None = None
        self._unsubs: list[CALLBACK_TYPE] = []
        self._lock = asyncio.Lock()
        self._auto_unsub: CALLBACK_TYPE | None = None
        self.custom: dict[str, dict[str, dict[str, Any]]] = {}
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )

    async def async_setup(self) -> None:
        """Charge les ambiances perso et active la synchro automatique."""
        data = await self._store.async_load() or {}
        self.custom = data.get("ambiances", {})
        if (
            self._opt(CONF_AUTO_SYNC, DEFAULT_AUTO_SYNC)
            and self.source
            and self.source.startswith("media_player.")
        ):
            self._auto_unsub = async_track_state_change_event(
                self.hass, [self.source], self._async_auto_sync
            )

    @callback
    def _async_auto_sync(self, event: Event) -> None:
        new = event.data.get("new_state")
        if new is None:
            return
        if new.state in AUTO_START_STATES and not self.sync_enabled:
            self.hass.async_create_task(self.async_start_sync())
        elif new.state in AUTO_STOP_STATES and self.sync_enabled:
            self.hass.async_create_task(self.async_stop_sync())

    @property
    def ambiance_options(self) -> list[str]:
        """Ambiances intégrées puis ambiances enregistrées."""
        return [NO_AMBIANCE, *AMBIANCES, *sorted(self.custom)]

    async def async_save_custom(self, name: str) -> None:
        """Enregistre l'état actuel de toutes les lumières sous un nom."""
        name = name.strip()
        if not name or name in AMBIANCES or name == NO_AMBIANCE:
            raise ValueError("Nom d'ambiance invalide ou déjà utilisé par une ambiance intégrée")
        snapshot: dict[str, dict[str, Any]] = {}
        for entity_id in self.lights:
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            if state.state != STATE_ON:
                snapshot[entity_id] = {"on": False}
                continue
            attrs = state.attributes
            item: dict[str, Any] = {"on": True}
            if attrs.get(ATTR_BRIGHTNESS) is not None:
                item[ATTR_BRIGHTNESS] = attrs[ATTR_BRIGHTNESS]
            if attrs.get(ATTR_EFFECT) and attrs.get(ATTR_EFFECT) not in ("none", "None"):
                item[ATTR_EFFECT] = attrs[ATTR_EFFECT]
            elif attrs.get(ATTR_COLOR_MODE) == ColorMode.COLOR_TEMP and attrs.get(
                ATTR_COLOR_TEMP_KELVIN
            ):
                item[ATTR_COLOR_TEMP_KELVIN] = attrs[ATTR_COLOR_TEMP_KELVIN]
            elif attrs.get(ATTR_RGB_COLOR):
                item[ATTR_RGB_COLOR] = list(attrs[ATTR_RGB_COLOR])
            snapshot[entity_id] = item
        self.custom[name] = snapshot
        await self._store.async_save({"ambiances": self.custom})
        self._notify()

    async def async_delete_custom(self, name: str) -> bool:
        """Supprime une ambiance enregistrée."""
        if self.custom.pop(name, None) is None:
            return False
        if self.ambiance == name:
            self.ambiance = NO_AMBIANCE
        await self._store.async_save({"ambiances": self.custom})
        self._notify()
        return True

    async def _async_apply_custom(self, name: str) -> None:
        calls = []
        for entity_id, item in self.custom[name].items():
            if entity_id not in self.lights:
                continue
            if not item.get("on"):
                calls.append(self._turn_off(entity_id))
                continue
            data = {ATTR_ENTITY_ID: entity_id}
            data.update({k: v for k, v in item.items() if k != "on"})
            calls.append(self._turn_on(data))
        await asyncio.gather(*calls, return_exceptions=True)
        self.ambiance = name
        self.current_rgb = None
        self.last_update = dt_util.utcnow()
        self._notify()

    # ------------------------------------------------------------------ options
    def _opt(self, key: str, default: Any) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key, default))

    @property
    def lights(self) -> list[str]:
        return list(self._opt(CONF_LIGHTS, []))

    @property
    def source(self) -> str | None:
        return self._opt(CONF_SOURCE, None) or None

    @property
    def signal(self) -> str:
        return SIGNAL_UPDATE.format(self.entry.entry_id)

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, self.signal)

    def _is_slow(self, entity_id: str) -> bool:
        entry = er.async_get(self.hass).async_get(entity_id)
        return bool(entry and entry.platform in SLOW_PLATFORMS)

    # ------------------------------------------------------------- synchro écran
    async def async_start_sync(self) -> None:
        """Active la synchro avec la TV / le PC."""
        if self.sync_enabled:
            return
        self.sync_enabled = True
        self.ambiance = NO_AMBIANCE
        self._last_picture = None
        self._native_lights = set()

        if self._opt(CONF_NATIVE_SYNC, DEFAULT_NATIVE_SYNC):
            await self._start_native_modes()

        interval = max(1, int(self._opt(CONF_INTERVAL, DEFAULT_INTERVAL)))
        self._unsubs.append(
            async_track_time_interval(self.hass, self._async_tick, timedelta(seconds=interval))
        )
        if self.source:
            self._unsubs.append(
                async_track_state_change_event(self.hass, [self.source], self._async_source_changed)
            )
        self._notify()
        await self._async_tick()

    async def async_stop_sync(self) -> None:
        """Coupe la synchro (les lumières gardent leur dernière couleur)."""
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        self.sync_enabled = False
        self._native_lights = set()
        self._notify()

    async def _start_native_modes(self) -> None:
        """Govee DreamView / SignalRGB Screen Ambience gèrent eux-mêmes l'écran."""
        calls = []
        for entity_id in self.lights:
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            effects = state.attributes.get(ATTR_EFFECT_LIST) or []
            effect = next((e for e in NATIVE_SCREEN_EFFECTS if e in effects), None)
            if effect is None:
                continue
            self._native_lights.add(entity_id)
            calls.append(self._turn_on({ATTR_ENTITY_ID: entity_id, ATTR_EFFECT: effect}))
        if calls:
            await asyncio.gather(*calls, return_exceptions=True)
            _LOGGER.debug("Modes natifs écran activés : %s", self._native_lights)

    @callback
    def _async_source_changed(self, event: Event) -> None:
        self.hass.async_create_task(self._async_tick())

    async def _async_tick(self, _now: datetime | None = None) -> None:
        if not self.sync_enabled or self._lock.locked():
            return
        async with self._lock:
            rgb = await self._async_read_source()
            if rgb is None:
                return
            threshold = self._opt(CONF_THRESHOLD, DEFAULT_THRESHOLD)
            if color_distance(rgb, self.current_rgb) < threshold:
                return
            self.current_rgb = rgb
            self.last_update = dt_util.utcnow()
            await self.async_apply_color(rgb, self.brightness, sync_mode=True)
            self._notify()

    async def _async_read_source(self) -> tuple[int, int, int] | None:
        """Lit la couleur depuis la source (pochette, caméra ou lumière)."""
        source = self.source
        if not source:
            return None
        state = self.hass.states.get(source)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_OFF):
            return None

        domain = source.split(".", 1)[0]
        if domain == "light":
            rgb = state.attributes.get(ATTR_RGB_COLOR)
            return tuple(rgb) if rgb else None  # type: ignore[return-value]

        picture: str | None = state.attributes.get("entity_picture")
        if not picture:
            return None
        # Pochette média : on ne recalcule que si l'image change.
        if domain != "camera" and picture == self._last_picture:
            return self.current_rgb
        self._last_picture = picture

        data = await self._async_fetch(picture)
        if data is None:
            return None
        result = await self.hass.async_add_executor_job(dominant_color, data)
        return result[0] if result else None

    async def _async_fetch(self, picture: str) -> bytes | None:
        if picture.startswith("/"):
            try:
                base = get_url(self.hass, allow_external=False)
            except NoURLAvailableError:
                base = get_url(self.hass)
            url = f"{base}{picture}"
        else:
            url = picture
        session = async_get_clientsession(self.hass, verify_ssl=False)
        try:
            async with asyncio.timeout(8):
                resp = await session.get(url)
                if resp.status != 200:
                    _LOGGER.debug("Image source HTTP %s : %s", resp.status, url)
                    return None
                return await resp.read()
        except Exception as err:  # réseau, délai, réponse invalide
            _LOGGER.debug("Impossible de lire l'image source : %s", err)
            return None

    # ---------------------------------------------------------- envoi couleurs
    async def async_apply_color(
        self,
        rgb: tuple[int, int, int],
        brightness: int,
        *,
        sync_mode: bool = False,
        turn_on_off_lights: bool = False,
    ) -> None:
        """Envoie une couleur à toutes les lumières (en parallèle)."""
        only_on = self._opt(CONF_ONLY_ON, DEFAULT_ONLY_ON) and not turn_on_off_lights
        slow_interval = self._opt(CONF_SLOW_INTERVAL, DEFAULT_SLOW_INTERVAL)
        now = time.monotonic()
        calls = []
        for entity_id in self.lights:
            if sync_mode and entity_id in self._native_lights:
                continue
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            if only_on and state.state != STATE_ON:
                continue
            if sync_mode and self._is_slow(entity_id):
                if now - self._last_sent.get(entity_id, 0) < slow_interval:
                    continue
            self._last_sent[entity_id] = now
            calls.append(self._turn_on(self._color_data(state, rgb, None, brightness)))
        if calls:
            await asyncio.gather(*calls, return_exceptions=True)

    def _color_data(
        self,
        state: Any,
        rgb: tuple[int, int, int] | None,
        kelvin: int | None,
        brightness: int,
    ) -> dict[str, Any]:
        """Adapte la commande aux capacités de chaque lumière."""
        modes = set(state.attributes.get(ATTR_SUPPORTED_COLOR_MODES) or [])
        data: dict[str, Any] = {ATTR_ENTITY_ID: state.entity_id}
        if modes - {ColorMode.ONOFF}:
            data[ATTR_BRIGHTNESS_PCT] = brightness
        if not self._is_slow(state.entity_id):
            data[ATTR_TRANSITION] = self._opt(CONF_TRANSITION, DEFAULT_TRANSITION)

        if kelvin is not None and ColorMode.COLOR_TEMP in modes:
            data[ATTR_COLOR_TEMP_KELVIN] = kelvin
        elif modes & COLOR_MODES_RGB:
            if rgb is None and kelvin is not None:
                rgb = tuple(round(c) for c in color_util.color_temperature_to_rgb(kelvin))
            if rgb is not None:
                data[ATTR_RGB_COLOR] = list(rgb)
        elif ColorMode.COLOR_TEMP in modes and rgb is not None:
            data[ATTR_COLOR_TEMP_KELVIN] = rgb_to_kelvin(rgb)
        return data

    async def _turn_on(self, data: dict[str, Any]) -> None:
        try:
            await self.hass.services.async_call("light", "turn_on", data, blocking=True)
        except Exception as err:  # une lampe en panne ne bloque pas les autres
            _LOGGER.warning("Échec sur %s : %s", data.get(ATTR_ENTITY_ID), err)

    async def _turn_off(self, entity_id: str) -> None:
        try:
            await self.hass.services.async_call(
                "light", "turn_off", {ATTR_ENTITY_ID: entity_id}, blocking=True
            )
        except Exception as err:
            _LOGGER.warning("Échec extinction %s : %s", entity_id, err)

    # --------------------------------------------------------------- ambiances
    async def async_apply_ambiance(self, key: str) -> None:
        """Applique une ambiance à toute la maison (coupe la synchro écran)."""
        if key == NO_AMBIANCE:
            self.ambiance = NO_AMBIANCE
            self._notify()
            return
        if self.sync_enabled:
            await self.async_stop_sync()
        if key in self.custom:
            await self._async_apply_custom(key)
            return
        ambiance: Ambiance = AMBIANCES[key]

        calls = []
        palette_index = 0
        for entity_id in sorted(self.lights):
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            if ambiance.all_off or any(w in entity_id for w in ambiance.off_match):
                calls.append(self._turn_off(entity_id))
                continue

            effects = state.attributes.get(ATTR_EFFECT_LIST) or []
            effect = next((e for e in ambiance.effects if e in effects), None)
            if effect:
                data = {ATTR_ENTITY_ID: entity_id, ATTR_EFFECT: effect}
                modes = set(state.attributes.get(ATTR_SUPPORTED_COLOR_MODES) or [])
                if modes - {ColorMode.ONOFF}:
                    data[ATTR_BRIGHTNESS_PCT] = ambiance.brightness
                calls.append(self._turn_on(data))
                continue

            rgb = None
            if ambiance.palette:
                rgb = ambiance.palette[palette_index % len(ambiance.palette)]
                palette_index += 1
            calls.append(
                self._turn_on(self._color_data(state, rgb, ambiance.kelvin, ambiance.brightness))
            )

        await asyncio.gather(*calls, return_exceptions=True)
        self.ambiance = key
        self.current_rgb = ambiance.palette[0] if ambiance.palette else None
        self.last_update = dt_util.utcnow()
        self._notify()

    async def async_set_brightness(self, value: int) -> None:
        self.brightness = int(value)
        if self.sync_enabled and self.current_rgb:
            await self.async_apply_color(self.current_rgb, self.brightness, sync_mode=True)
        self._notify()

    async def async_shutdown(self) -> None:
        if self._auto_unsub:
            self._auto_unsub()
            self._auto_unsub = None
        await self.async_stop_sync()
