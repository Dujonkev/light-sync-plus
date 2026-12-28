"""Cœur de Light Sync Plus : synchro écran + ambiances."""

from __future__ import annotations

import asyncio
import contextlib
from datetime import datetime, timedelta
import logging
import time
from typing import Any
from urllib.parse import urlparse

from homeassistant.components import camera
from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_BRIGHTNESS_PCT,
    ATTR_COLOR_MODE,
    ATTR_COLOR_TEMP_KELVIN,
    ATTR_EFFECT,
    ATTR_EFFECT_LIST,
    ATTR_RGB_COLOR,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    ColorMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_HOMEASSISTANT_STARTED,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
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
from .color import color_distance, dominant_color, dominant_palette, rgb_to_kelvin
from .const import (
    AUTO_START_STATES,
    AUTO_STOP_STATES,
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
    DEFAULT_CEILING_KEYWORDS,
    DEFAULT_INTERVAL,
    DEFAULT_MULTI_COLOR,
    DEFAULT_NATIVE_SYNC,
    DEFAULT_ONLY_ON,
    DEFAULT_SLOW_INTERVAL,
    DEFAULT_THRESHOLD,
    DEFAULT_TRANSITION,
    DOMAIN,
    MAX_IMAGE_BYTES,
    NATIVE_SCREEN_EFFECTS,
    SIGNAL_UPDATE,
    SLOW_PLATFORMS,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

FLASH_ON = 0.6
FLASH_OFF = 0.4
WAKE_STEP_S = 30
_FETCH_CHUNK_BYTES = 65536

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
        self.current_palette: list[tuple[int, int, int]] = []
        self.last_update: datetime | None = None
        self.brightness: int = self._opt(CONF_BRIGHTNESS, DEFAULT_BRIGHTNESS)
        self._last_sent: dict[str, float] = {}
        self._light_rgb: dict[str, tuple[int, int, int]] = {}
        self._native_lights: set[str] = set()
        self._last_picture: str | None = None
        self._unsubs: list[CALLBACK_TYPE] = []
        self._lock = asyncio.Lock()
        self._flash_lock = asyncio.Lock()
        self._pending_tick = False
        self._auto_unsub: CALLBACK_TYPE | None = None
        self._circadian_unsub: CALLBACK_TYPE | None = None
        self._circadian_state_unsub: CALLBACK_TYPE | None = None
        self._circadian_start_unsub: CALLBACK_TYPE | None = None
        self.circadian = False
        self.circadian_kelvin_now: int | None = None
        self.alerting = False
        self.wake_up_active = False
        self.wake_up_progress: int | None = None
        self._wake_up_task: asyncio.Task[None] | None = None
        self._fade_task: asyncio.Task[None] | None = None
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
            self.entry.async_create_task(self.hass, self.async_start_sync())
        elif new.state in AUTO_STOP_STATES and self.sync_enabled:
            self.entry.async_create_task(self.hass, self.async_stop_sync())

    @property
    def ambiance_options(self) -> list[str]:
        """Ambiances intégrées puis ambiances enregistrées."""
        return [NO_AMBIANCE, *AMBIANCES, *sorted(self.custom)]

    async def async_save_custom(self, name: str) -> None:
        """Enregistre l'état actuel de toutes les lumières sous un nom."""
        name = name.strip()
        if not name or name in AMBIANCES or name == NO_AMBIANCE:
            raise ValueError("Nom d'ambiance invalide ou déjà utilisé par une ambiance intégrée")
        snapshot = self._snapshot(self.lights)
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

    def _snapshot(self, entity_ids: list[str]) -> dict[str, dict[str, Any]]:
        """État restaurable des lumières (allumée, luminosité, couleur, effet)."""
        snapshot: dict[str, dict[str, Any]] = {}
        for entity_id in entity_ids:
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
        return snapshot

    async def _restore(self, snapshot: dict[str, dict[str, Any]]) -> None:
        calls = []
        for entity_id, item in snapshot.items():
            if not item.get("on"):
                calls.append(self._turn_off(entity_id))
                continue
            data = {ATTR_ENTITY_ID: entity_id}
            data.update({k: v for k, v in item.items() if k != "on"})
            calls.append(self._turn_on(data))
        await asyncio.gather(*calls, return_exceptions=True)

    async def _async_apply_custom(self, name: str) -> None:
        await self._restore({e: i for e, i in self.custom[name].items() if e in self.lights})
        self.ambiance = name
        self.current_rgb = None
        self.current_palette = []
        self._light_rgb.clear()
        self.last_update = dt_util.utcnow()
        self._notify()

    # ------------------------------------------------------------------ options
    def _opt(self, key: str, default: Any) -> Any:
        return self.entry.options.get(key, self.entry.data.get(key, default))

    @property
    def lights(self) -> list[str]:
        return list(self._opt(CONF_LIGHTS, []))

    @property
    def ceiling_lights(self) -> list[str]:
        return list(self._opt(CONF_CEILING_LIGHTS, []))

    @property
    def multi_color_mode(self) -> bool:
        return bool(self._opt(CONF_MULTI_COLOR, DEFAULT_MULTI_COLOR))

    @property
    def native_lights(self) -> frozenset[str]:
        """Lumières actuellement gérées par leur mode écran natif."""
        return frozenset(self._native_lights)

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

    def _is_ceiling_light(self, entity_id: str) -> bool:
        """Détermine si une lumière est un plafonnier/éclairage principal."""
        configured = self.ceiling_lights
        if configured:
            return entity_id in configured
        lowered = entity_id.lower()
        return any(keyword in lowered for keyword in DEFAULT_CEILING_KEYWORDS)

    # ------------------------------------------------------------- synchro écran
    async def async_start_sync(self) -> None:
        """Active la synchro avec la TV / le PC."""
        if self.sync_enabled:
            return
        self.sync_enabled = True
        self.ambiance = NO_AMBIANCE
        self._last_picture = None
        self._native_lights = set()
        self._light_rgb.clear()
        self._pending_tick = False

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
        self._pending_tick = False
        self._native_lights = set()
        self._light_rgb.clear()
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
        if self._lock.locked():
            self._pending_tick = True
            return
        self.entry.async_create_task(self.hass, self._async_tick())

    def _has_stale_lights(self, palette: list[tuple[int, int, int]]) -> bool:
        """Indique si au moins une lumière éligible attend encore la couleur cible."""
        only_on = self._opt(CONF_ONLY_ON, DEFAULT_ONLY_ON)
        slow_interval = self._opt(CONF_SLOW_INTERVAL, DEFAULT_SLOW_INTERVAL)
        now = time.monotonic()
        zonal_index = 0
        for entity_id in sorted(self.lights):
            if entity_id in self._native_lights:
                continue
            target_rgb = palette[zonal_index % len(palette)]
            zonal_index += 1
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            if only_on and state.state != STATE_ON:
                continue
            if self._light_rgb.get(entity_id) == target_rgb:
                continue
            if self._is_slow(entity_id) and now - self._last_sent.get(entity_id, 0) < slow_interval:
                continue
            return True
        return False

    async def _async_tick(self, _now: datetime | None = None) -> None:
        if not self.sync_enabled:
            return
        if self._lock.locked():
            self._pending_tick = True
            return

        while self.sync_enabled:
            self._pending_tick = False
            async with self._lock:
                if not self.sync_enabled:
                    return
                palette = await self._async_read_source()
                if palette:
                    rgb = palette[0]
                    threshold = self._opt(CONF_THRESHOLD, DEFAULT_THRESHOLD)
                    changed = color_distance(rgb, self.current_rgb) >= threshold or (
                        self.multi_color_mode and palette != self.current_palette
                    )
                    effective_palette = palette if changed else (self.current_palette or palette)
                    if changed or self._has_stale_lights(effective_palette):
                        if changed:
                            self.current_rgb = rgb
                            self.current_palette = palette
                            self.last_update = dt_util.utcnow()
                        await self.async_apply_palette(
                            effective_palette,
                            self.brightness,
                            sync_mode=True,
                            force_all=changed,
                        )
                        self._notify()
            if not self._pending_tick:
                break

    async def _async_read_source(self) -> list[tuple[int, int, int]] | None:
        """Lit la couleur ou palette depuis la source (pochette, caméra ou lumière)."""
        source = self.source
        if not source:
            return None
        state = self.hass.states.get(source)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_OFF):
            return None

        domain = source.split(".", 1)[0]
        if domain == "light":
            rgb = state.attributes.get(ATTR_RGB_COLOR)
            return [tuple(rgb)] if rgb else None  # type: ignore[list-item]

        if domain == "camera":
            try:
                img = await camera.async_get_image(self.hass, source)
                data = img.content
            except Exception as err:
                _LOGGER.debug("Impossible de lire l'image caméra (%s)", type(err).__name__)
                return None
            return await self._async_extract_palette(data)

        picture: str | None = state.attributes.get("entity_picture")
        if not picture:
            return None
        # Pochette média : on ne recalcule que si l'image change.
        if picture == self._last_picture:
            if self.current_palette:
                return self.current_palette
            return [self.current_rgb] if self.current_rgb else None

        data = await self._async_fetch(picture)
        if data is None:
            return None
        palette = await self._async_extract_palette(data)
        if palette:
            self._last_picture = picture
        return palette

    async def _async_extract_palette(self, data: bytes) -> list[tuple[int, int, int]] | None:
        if self.multi_color_mode:
            palette = await self.hass.async_add_executor_job(dominant_palette, data, 3)
            return palette or None
        result = await self.hass.async_add_executor_job(dominant_color, data)
        return [result[0]] if result else None

    async def _async_fetch(self, picture: str) -> bytes | None:
        if picture.startswith("/"):
            try:
                try:
                    base = get_url(self.hass, allow_external=False)
                except NoURLAvailableError:
                    base = get_url(self.hass)
            except NoURLAvailableError:
                _LOGGER.debug("Impossible de déterminer l'URL Home Assistant")
                return None
            url = f"{base}{picture}"
        else:
            url = picture

        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            _LOGGER.debug("Schéma d'URL source refusé (%s)", parsed.scheme)
            return None

        session = async_get_clientsession(self.hass)
        try:
            async with asyncio.timeout(8), session.get(url) as resp:
                if resp.status != 200:
                    _LOGGER.debug("Image source HTTP %s", resp.status)
                    return None
                content_length = getattr(resp, "headers", {}).get("Content-Length")
                if content_length is not None:
                    with contextlib.suppress(ValueError):
                        if int(content_length) > MAX_IMAGE_BYTES:
                            _LOGGER.debug("Image source trop volumineuse (> %s)", MAX_IMAGE_BYTES)
                            return None
                chunks = bytearray()
                async for chunk in resp.content.iter_chunked(_FETCH_CHUNK_BYTES):
                    chunks.extend(chunk)
                    if len(chunks) > MAX_IMAGE_BYTES:
                        _LOGGER.debug("Image source trop volumineuse (> %s)", MAX_IMAGE_BYTES)
                        return None
                return bytes(chunks)
        except Exception as err:  # réseau, délai, réponse invalide
            _LOGGER.debug("Impossible de lire l'image source (%s)", type(err).__name__)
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
        """Envoie une couleur unique à toutes les lumières (en parallèle)."""
        await self.async_apply_palette(
            [rgb],
            brightness,
            sync_mode=sync_mode,
            turn_on_off_lights=turn_on_off_lights,
            force_all=True,
        )

    async def async_apply_palette(
        self,
        palette: list[tuple[int, int, int]],
        brightness: int,
        *,
        sync_mode: bool = False,
        turn_on_off_lights: bool = False,
        force_all: bool = True,
    ) -> None:
        """Envoie une couleur ou une palette zonale aux lumières (en parallèle)."""
        if not palette:
            return
        only_on = self._opt(CONF_ONLY_ON, DEFAULT_ONLY_ON) and not turn_on_off_lights
        slow_interval = self._opt(CONF_SLOW_INTERVAL, DEFAULT_SLOW_INTERVAL)
        now = time.monotonic()
        calls = []
        zonal_index = 0
        for entity_id in sorted(self.lights):
            if sync_mode and entity_id in self._native_lights:
                continue
            rgb = palette[zonal_index % len(palette)]
            zonal_index += 1
            state = self.hass.states.get(entity_id)
            if state is None or state.state == STATE_UNAVAILABLE:
                continue
            if only_on and state.state != STATE_ON:
                continue
            if not force_all and self._light_rgb.get(entity_id) == rgb:
                continue
            if sync_mode and self._is_slow(entity_id):
                if now - self._last_sent.get(entity_id, 0) < slow_interval:
                    continue
            self._last_sent[entity_id] = now
            self._light_rgb[entity_id] = rgb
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
            should_turn_off = (
                ambiance.all_off
                or (ambiance.turn_off_ceiling and self._is_ceiling_light(entity_id))
                or any(w in entity_id for w in ambiance.off_match)
            )
            if should_turn_off:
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
        self.current_palette = list(ambiance.palette)
        self.current_rgb = ambiance.palette[0] if ambiance.palette else None
        self._light_rgb.clear()
        self.last_update = dt_util.utcnow()
        self._notify()

    async def async_set_brightness(self, value: int) -> None:
        self.brightness = int(value)
        if self.sync_enabled and (self.current_palette or self.current_rgb):
            palette = self.current_palette or ([self.current_rgb] if self.current_rgb else [])
            await self.async_apply_palette(palette, self.brightness, sync_mode=True, force_all=True)
        self._notify()

    # ------------------------------------------------------- alerte lumineuse
    async def async_flash(
        self,
        rgb: tuple[int, int, int] = (255, 0, 0),
        count: int = 3,
        entity_ids: list[str] | None = None,
    ) -> None:
        """Fait clignoter les lumières puis remet exactement l'état d'avant.

        Par défaut, seulement les lumières locales (rapides) : les lumières
        cloud (Tuya, Govee cloud) répondent trop lentement pour clignoter.
        Sérialisée par un verrou pour éviter la corruption d'instantané.
        """
        async with self._flash_lock:
            targets = [
                e
                for e in (entity_ids or self.lights)
                if (s := self.hass.states.get(e)) is not None
                and s.state != STATE_UNAVAILABLE
                and (entity_ids or not self._is_slow(e))
            ]
            if not targets:
                return
            snapshot = self._snapshot(targets)
            was_syncing = self.sync_enabled
            if was_syncing:
                await self.async_stop_sync()
            self.alerting = True
            self._notify()
            try:
                for _ in range(max(1, count)):
                    turn_on_calls = []
                    for entity_id in targets:
                        state = self.hass.states.get(entity_id)
                        if state is None or state.state == STATE_UNAVAILABLE:
                            continue
                        turn_on_calls.append(
                            self._turn_on(
                                {
                                    **self._color_data(state, rgb, None, 100),
                                    ATTR_TRANSITION: 0,
                                }
                            )
                        )
                    if turn_on_calls:
                        await asyncio.gather(*turn_on_calls, return_exceptions=True)
                    await asyncio.sleep(FLASH_ON)
                    await asyncio.gather(
                        *(self._turn_off(e) for e in targets), return_exceptions=True
                    )
                    await asyncio.sleep(FLASH_OFF)
            finally:
                await self._restore(snapshot)
                self.alerting = False
                self._notify()
                if was_syncing:
                    await self.async_start_sync()

    # ------------------------------------------------- lumière selon l'heure
    @staticmethod
    def circadian_kelvin(elevation: float | None, hour: int) -> int:
        """Température de couleur selon la hauteur du soleil (ou l'heure)."""
        if elevation is None:
            if 7 <= hour < 17:
                return 4500
            if 17 <= hour < 21:
                return 3000
            return 2200
        if elevation <= -6:
            return 2200
        if elevation >= 30:
            return 5000
        # Interpolation entre crépuscule (-6°) et soleil haut (30°).
        return int(2200 + (elevation + 6) / 36 * (5000 - 2200))

    def _compute_circadian_kelvin(self) -> int:
        sun = self.hass.states.get("sun.sun")
        elevation = sun.attributes.get("elevation") if sun else None
        return self.circadian_kelvin(elevation, dt_util.now().hour)

    def _clear_circadian_listeners(self) -> None:
        if self._circadian_unsub:
            self._circadian_unsub()
            self._circadian_unsub = None
        if self._circadian_state_unsub:
            self._circadian_state_unsub()
            self._circadian_state_unsub = None
        if self._circadian_start_unsub:
            self._circadian_start_unsub()
            self._circadian_start_unsub = None

    async def async_set_circadian(self, enabled: bool) -> None:
        self._clear_circadian_listeners()
        self.circadian = enabled
        if enabled:
            self._circadian_unsub = async_track_time_interval(
                self.hass, self._async_circadian_tick, timedelta(minutes=5)
            )
            if self.lights:
                self._circadian_state_unsub = async_track_state_change_event(
                    self.hass, self.lights, self._async_circadian_light_turned_on
                )
            if self.hass.is_running:
                await self._async_circadian_tick()
            else:

                @callback
                def _on_ha_started(_event: Event) -> None:
                    self._circadian_start_unsub = None
                    if self.circadian:
                        self.entry.async_create_task(self.hass, self._async_circadian_tick())

                self._circadian_start_unsub = self.hass.bus.async_listen_once(
                    EVENT_HOMEASSISTANT_STARTED, _on_ha_started
                )
        else:
            self.circadian_kelvin_now = None
        self._notify()

    def _circadian_payload(
        self, state: Any, kelvin: int, transition: float
    ) -> dict[str, Any] | None:
        if state is None or state.state != STATE_ON:
            return None
        modes = set(state.attributes.get(ATTR_SUPPORTED_COLOR_MODES) or [])
        if ColorMode.COLOR_TEMP not in modes and not modes & COLOR_MODES_RGB:
            return None
        if state.attributes.get(ATTR_EFFECT) not in (None, "none", "None"):
            return None
        data = self._color_data(state, None, kelvin, 0)
        data.pop(ATTR_BRIGHTNESS_PCT, None)  # on garde la luminosité choisie
        if not self._is_slow(state.entity_id):
            data[ATTR_TRANSITION] = transition
        return data

    @callback
    def _async_circadian_light_turned_on(self, event: Event) -> None:
        """Applique immédiatement le Kelvin circadien lorsqu'une lumière s'allume."""
        if (
            not self.circadian
            or self.sync_enabled
            or self.alerting
            or self.ambiance != NO_AMBIANCE
            or not self.hass.is_running
        ):
            return
        old_state = event.data.get("old_state")
        new_state = event.data.get("new_state")
        if (
            new_state is None
            or new_state.state != STATE_ON
            or (old_state is not None and old_state.state != STATE_OFF)
        ):
            return
        entity_id = new_state.entity_id
        if self._is_slow(entity_id):
            return
        kelvin = self._compute_circadian_kelvin()
        self.circadian_kelvin_now = kelvin
        payload = self._circadian_payload(new_state, kelvin, transition=2)
        if payload is not None:
            self.entry.async_create_task(self.hass, self._turn_on(payload))
            self._notify()

    async def _async_circadian_tick(self, _now: datetime | None = None) -> None:
        if self.sync_enabled or self.alerting or self.ambiance != NO_AMBIANCE:
            return
        if not self.hass.is_running:
            return
        kelvin = self._compute_circadian_kelvin()
        self.circadian_kelvin_now = kelvin
        calls = []
        for entity_id in self.lights:
            if self._is_slow(entity_id):
                continue
            state = self.hass.states.get(entity_id)
            payload = self._circadian_payload(state, kelvin, transition=30)
            if payload is not None:
                calls.append(self._turn_on(payload))
        if calls:
            await asyncio.gather(*calls, return_exceptions=True)
        self._notify()

    # ---------------------------------------------------------------- réveil
    async def async_start_wake_up(
        self, entity_ids: list[str], minutes: float = 20, brightness: int = 80
    ) -> None:
        """Lance un réveil progressif suivi (annule tout réveil précédent)."""
        await self.async_stop_wake_up()
        self._wake_up_task = self.entry.async_create_background_task(
            self.hass,
            self.async_wake_up(entity_ids, minutes, brightness),
            f"{DOMAIN}_reveil_{self.entry.entry_id}",
        )

    async def async_stop_wake_up(self) -> bool:
        """Annule un réveil progressif ou une extinction douce en cours."""
        faded = await self.async_stop_fade_out()
        task = self._wake_up_task
        if task is not None and not task.done():
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            self._wake_up_task = None
            return True
        if self.wake_up_active or self.wake_up_progress is not None:
            self.wake_up_active = False
            self.wake_up_progress = None
            self._notify()
        return faded

    async def async_wake_up(
        self, entity_ids: list[str], minutes: float = 20, brightness: int = 80
    ) -> None:
        """Monte doucement les lumières (lever de soleil) en `minutes`.

        Si l'utilisateur éteint manuellement une lumière pendant la montée,
        celle-ci est retirée du réveil pour ne pas la rallumer au palier suivant.
        """
        active_lights = list(dict.fromkeys(entity_ids))
        if not active_lights:
            return

        cancelled_lights: set[str] = set()
        ramped_lights: set[str] = set()

        @callback
        def _on_wake_light_change(event: Event) -> None:
            entity_id = event.data.get("entity_id")
            old_state = event.data.get("old_state")
            new_state = event.data.get("new_state")
            if (
                entity_id in ramped_lights
                and old_state is not None
                and old_state.state == STATE_ON
                and new_state is not None
                and new_state.state == STATE_OFF
            ):
                cancelled_lights.add(entity_id)
                _LOGGER.debug("Réveil interrompu manuellement pour %s", entity_id)

        unsub = async_track_state_change_event(self.hass, active_lights, _on_wake_light_change)
        self.wake_up_active = True
        self.wake_up_progress = 0
        self._notify()

        steps = max(1, int(minutes * 60 // WAKE_STEP_S))
        try:
            for step in range(1, steps + 1):
                remaining = [e for e in active_lights if e not in cancelled_lights]
                if not remaining:
                    break
                ratio = step / steps
                kelvin = int(2000 + ratio * 2000)
                level = max(1, round(brightness * ratio))
                calls = []
                for entity_id in remaining:
                    state = self.hass.states.get(entity_id)
                    if state is None or state.state == STATE_UNAVAILABLE:
                        continue
                    data = self._color_data(state, None, kelvin, level)
                    data[ATTR_TRANSITION] = min(WAKE_STEP_S, 10)
                    ramped_lights.add(entity_id)
                    calls.append(self._turn_on(data))
                if calls:
                    await asyncio.gather(*calls, return_exceptions=True)
                self.wake_up_progress = round(ratio * 100)
                self._notify()
                if step < steps:
                    await asyncio.sleep(WAKE_STEP_S)
        finally:
            unsub()
            self.wake_up_active = False
            self.wake_up_progress = None
            if self._wake_up_task is asyncio.current_task():
                self._wake_up_task = None
            self._notify()

    async def async_start_fade_out(
        self, entity_ids: list[str] | None = None, minutes: float = 15
    ) -> None:
        """Baisse doucement les lumières puis les éteint (coucher)."""
        await self.async_stop_wake_up()
        self._fade_task = self.entry.async_create_background_task(
            self.hass,
            self.async_fade_out(entity_ids, minutes),
            f"{DOMAIN}_extinction_{self.entry.entry_id}",
        )

    async def async_stop_fade_out(self) -> bool:
        """Annule une extinction douce : les lumières restent à leur niveau actuel."""
        task, self._fade_task = self._fade_task, None
        if task is None or task.done():
            return False
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        return True

    async def async_fade_out(
        self, entity_ids: list[str] | None = None, minutes: float = 15
    ) -> None:
        """Part de la luminosité de chaque lumière et descend jusqu'à l'extinction.

        Une lumière éteinte, ou rallumée plus fort à la main, est laissée tranquille.
        """
        levels: dict[str, float] = {}
        for entity_id in dict.fromkeys(entity_ids or self.lights):
            state = self.hass.states.get(entity_id)
            if state is not None and state.state == STATE_ON:
                raw = state.attributes.get(ATTR_BRIGHTNESS)
                levels[entity_id] = float(raw if raw is not None else 255) / 255 * 100
        if not levels:
            return
        # Comparé au dernier niveau observé : une lampe lente à répondre n'est pas
        # prise pour une lampe rallumée à la main.
        seen = dict(levels)
        steps = max(1, int(minutes * 60 // WAKE_STEP_S))
        for step in range(1, steps + 1):
            await asyncio.sleep(WAKE_STEP_S)
            ratio = 1 - step / steps
            calls = []
            for entity_id in list(seen):
                state = self.hass.states.get(entity_id)
                if state is None or state.state != STATE_ON:
                    del seen[entity_id]
                    continue
                raw = state.attributes.get(ATTR_BRIGHTNESS)
                current = seen[entity_id] if raw is None else float(raw) / 255 * 100
                if current > seen[entity_id] + 10:
                    del seen[entity_id]
                    continue
                seen[entity_id] = current
                if step == steps:
                    calls.append(self._turn_off(entity_id))
                    continue
                level = max(1, round(levels[entity_id] * ratio))
                calls.append(
                    self._turn_on(
                        {
                            ATTR_ENTITY_ID: entity_id,
                            ATTR_BRIGHTNESS_PCT: level,
                            ATTR_TRANSITION: min(WAKE_STEP_S, 10),
                        }
                    )
                )
            if calls:
                await asyncio.gather(*calls, return_exceptions=True)
            if not seen:
                return

    async def async_shutdown(self) -> None:
        self._clear_circadian_listeners()
        if self._auto_unsub:
            self._auto_unsub()
            self._auto_unsub = None
        await self.async_stop_wake_up()
        await self.async_stop_sync()
