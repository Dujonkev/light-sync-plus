"""Integration tests for Light Sync Plus."""

from __future__ import annotations

import asyncio
import io
from logging import DEBUG
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from PIL import Image
import pytest

from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.network import NoURLAvailableError
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.light_sync_plus.color import dominant_color
from custom_components.light_sync_plus.const import (
    CONF_CEILING_LIGHTS,
    CONF_MULTI_COLOR,
    DOMAIN,
    MAX_IMAGE_BYTES,
)
from custom_components.light_sync_plus.manager import LightSyncManager


def _make_png(color: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", (40, 40), color)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _make_three_band_png() -> bytes:
    img = Image.new("RGB", (90, 40))
    for x in range(90):
        for y in range(40):
            if x < 30:
                img.putpixel((x, y), (240, 10, 10))
            elif x < 60:
                img.putpixel((x, y), (10, 240, 10))
            else:
                img.putpixel((x, y), (10, 10, 240))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def _entity_by_suffix(hass, suffix: str) -> str:
    return next(
        e.entity_id for e in er.async_get(hass).entities.values() if e.unique_id.endswith(suffix)
    )


def test_dominant_color_prefers_saturated() -> None:
    img = Image.new("RGB", (100, 100), (10, 10, 10))
    for x in range(40):
        for y in range(100):
            img.putpixel((x, y), (200, 30, 30))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    rgb, _ = dominant_color(buf.getvalue())
    assert rgb[0] > 200 and rgb[1] < 60 and rgb[2] < 60


async def _setup(hass, source: str = "light.source", extra_data: dict | None = None):
    hass.states.async_set("light.hue", "on", {"supported_color_modes": ["color_temp", "xy"]})
    hass.states.async_set("light.white", "on", {"supported_color_modes": ["color_temp"]})
    hass.states.async_set("light.off", "off", {"supported_color_modes": ["rgb"]})
    hass.states.async_set("light.plafond", "on", {"supported_color_modes": ["rgb"]})
    hass.states.async_set(
        "light.govee",
        "on",
        {"supported_color_modes": ["rgb"], "effect_list": ["Video: Movie", "Scene: Party-A"]},
    )
    hass.states.async_set("light.source", "on", {"rgb_color": (0, 0, 255)})
    data = {
        "lights": ["light.hue", "light.white", "light.off", "light.plafond", "light.govee"],
        "source": source,
    }
    if extra_data:
        data.update(extra_data)
    entry = MockConfigEntry(domain=DOMAIN, title="Synchro", data=data)
    entry.add_to_hass(hass)
    on = async_mock_service(hass, "light", "turn_on")
    off = async_mock_service(hass, "light", "turn_off")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, on, off


async def test_entities_created(hass) -> None:
    await _setup(hass)
    assert len(hass.states.async_all("switch")) == 2
    assert len(hass.states.async_all("select")) == 1
    assert len(hass.states.async_all("number")) == 1
    assert len(hass.states.async_all("sensor")) == 3
    assert len(hass.states.async_all("binary_sensor")) == 1
    assert len(hass.states.async_all("button")) == 1


async def test_screen_sync(hass) -> None:
    _, on, _ = await _setup(hass)
    switch = _entity_by_suffix(hass, "synchro_ecran")
    color_sensor = _entity_by_suffix(hass, "couleur_actuelle")
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.govee"]["effect"] == "Video: Movie"  # mode natif
    assert by["light.hue"]["rgb_color"] == [0, 0, 255]
    assert by["light.white"]["color_temp_kelvin"] == 5000
    assert "light.off" not in by  # seulement les lumières allumées
    assert hass.states.get(switch).state == "on"
    assert hass.states.get(switch).attributes["lumieres_mode_natif"] == ["light.govee"]
    assert hass.states.get(color_sensor).state == "#0000FF"

    # changement de couleur de la source -> suivi, Govee laissé en natif
    on.clear()
    hass.states.async_set("light.source", "on", {"rgb_color": (255, 0, 0)})
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.hue"]["rgb_color"] == [255, 0, 0]
    assert "light.govee" not in by

    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    assert hass.states.get(switch).state == "off"


async def test_ambiance(hass) -> None:
    _, on, off = await _setup(hass)
    select = hass.states.async_all("select")[0].entity_id
    await hass.services.async_call(
        "select", "select_option", {"entity_id": select, "option": "fete"}, blocking=True
    )
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.govee"]["effect"] == "Scene: Party-A"
    assert "rgb_color" in by["light.hue"]
    assert by["light.off"]["brightness_pct"] == 85  # les ambiances allument tout
    assert hass.states.get(select).state == "fete"

    on.clear()
    await hass.services.async_call(
        DOMAIN, "appliquer_ambiance", {"ambiance": "cinema"}, blocking=True
    )
    await hass.async_block_till_done()
    assert any(c.data["entity_id"] == "light.plafond" for c in off)  # repli neutre plafonnier
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.govee"]["effect"] == "Video: Movie"
    assert hass.states.get(select).state == "cinema"


async def test_configurable_ceiling_lights_overrides_fallback(hass) -> None:
    _, _, off = await _setup(hass, extra_data={CONF_CEILING_LIGHTS: ["light.hue"]})
    await hass.services.async_call(
        DOMAIN, "appliquer_ambiance", {"ambiance": "cinema"}, blocking=True
    )
    await hass.async_block_till_done()
    turned_off = {c.data["entity_id"] for c in off}
    assert "light.hue" in turned_off
    assert "light.plafond" not in turned_off


async def test_sync_color_service(hass) -> None:
    _, on, _ = await _setup(hass)
    await hass.services.async_call(
        DOMAIN,
        "synchroniser_couleur",
        {"rgb_color": [0, 255, 0], "brightness_pct": 40},
        blocking=True,
    )
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.off"]["rgb_color"] == [0, 255, 0]
    assert by["light.hue"]["brightness_pct"] == 40


async def test_unload(hass) -> None:
    entry, _, _ = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_custom_ambiance_saved_and_applied(hass) -> None:
    _, on, off = await _setup(hass)
    hass.states.async_set(
        "light.hue",
        "on",
        {
            "supported_color_modes": ["color_temp", "xy"],
            "color_mode": "color_temp",
            "color_temp_kelvin": 2700,
            "brightness": 120,
        },
    )
    hass.states.async_set("light.white", "off", {"supported_color_modes": ["color_temp"]})
    await hass.services.async_call(DOMAIN, "enregistrer_ambiance", {"nom": "Canapé"}, blocking=True)
    select = hass.states.async_all("select")[0].entity_id
    await hass.async_block_till_done()
    assert "Canapé" in hass.states.get(select).attributes["options"]

    on.clear()
    off.clear()
    await hass.services.async_call(
        "select", "select_option", {"entity_id": select, "option": "Canapé"}, blocking=True
    )
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.hue"]["color_temp_kelvin"] == 2700
    assert by["light.hue"]["brightness"] == 120
    assert any(c.data["entity_id"] == "light.white" for c in off)
    assert hass.states.get(select).state == "Canapé"

    await hass.services.async_call(DOMAIN, "supprimer_ambiance", {"nom": "Canapé"}, blocking=True)
    await hass.async_block_till_done()
    assert "Canapé" not in hass.states.get(select).attributes["options"]


async def test_auto_sync_follows_player(hass) -> None:
    hass.states.async_set("media_player.tv", "idle", {})
    hass.states.async_set("light.hue", "on", {"supported_color_modes": ["xy"]})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Synchro",
        data={"lights": ["light.hue"], "source": "media_player.tv", "auto_sync": True},
    )
    entry.add_to_hass(hass)
    async_mock_service(hass, "light", "turn_on")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    switch = _entity_by_suffix(hass, "synchro_ecran")
    assert hass.states.get(switch).state == "off"
    hass.states.async_set("media_player.tv", "playing", {})
    await hass.async_block_till_done()
    assert hass.states.get(switch).state == "on"
    hass.states.async_set("media_player.tv", "off", {})
    await hass.async_block_till_done()
    assert hass.states.get(switch).state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_flash_then_restore_and_concurrent_serialization(hass) -> None:
    _, on, off = await _setup(hass)
    hass.states.async_set(
        "light.hue",
        "on",
        {
            "supported_color_modes": ["color_temp", "xy"],
            "color_mode": "color_temp",
            "color_temp_kelvin": 3000,
            "brightness": 90,
        },
    )
    with (
        patch("custom_components.light_sync_plus.manager.FLASH_ON", 0),
        patch("custom_components.light_sync_plus.manager.FLASH_OFF", 0),
    ):
        await asyncio.gather(
            hass.services.async_call(
                DOMAIN,
                "alerte_lumineuse",
                {"clignotements": 2, "lumieres": ["light.hue"]},
                blocking=True,
            ),
            hass.services.async_call(
                DOMAIN,
                "alerte_lumineuse",
                {"clignotements": 1, "lumieres": ["light.hue"]},
                blocking=True,
            ),
        )
    hue_on = [c.data for c in on if c.data["entity_id"] == "light.hue"]
    assert hue_on[-1]["color_temp_kelvin"] == 3000
    assert hue_on[-1]["brightness"] == 90
    assert len([c for c in off if c.data["entity_id"] == "light.hue"]) == 3


async def test_circadian_switch_sensor_and_instant_turn_on(hass) -> None:
    assert LightSyncManager.circadian_kelvin(-10, 23) == 2200
    assert LightSyncManager.circadian_kelvin(40, 12) == 5000
    assert 2200 < LightSyncManager.circadian_kelvin(10, 18) < 5000

    _, on, _ = await _setup(hass)
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 45})

    switch = _entity_by_suffix(hass, "lumiere_selon_heure")
    circ_sensor = _entity_by_suffix(hass, "temperature_circadienne")
    on.clear()
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.white"]["color_temp_kelvin"] == 5000
    assert "brightness_pct" not in by["light.white"]
    assert hass.states.get(switch).attributes["temperature_kelvin"] == 5000
    assert hass.states.get(circ_sensor).state == "5000"

    # Light turning on while circadian is active immediately receives circadian color
    on.clear()
    hass.states.async_set("light.off", "on", {"supported_color_modes": ["color_temp"]})
    await hass.async_block_till_done()
    assert any(
        c.data["entity_id"] == "light.off" and c.data.get("color_temp_kelvin") == 5000 for c in on
    )

    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)


async def test_wake_up_and_manual_off_override(hass) -> None:
    _, on, _ = await _setup(hass)
    on.clear()
    manager = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    with patch("custom_components.light_sync_plus.manager.WAKE_STEP_S", 0.01):
        await manager.async_wake_up(["light.white"], minutes=0.05, brightness=60)
    levels = [c.data["brightness_pct"] for c in on if c.data["entity_id"] == "light.white"]
    assert levels == sorted(levels)
    assert levels[-1] == 60

    # Manual turn-off mid-ramp stops further wake-up steps for that light
    on.clear()
    hass.states.async_set("light.white", "on", {"supported_color_modes": ["color_temp"]})

    async def _turn_off_after_first_step() -> None:
        await asyncio.sleep(0.015)
        hass.states.async_set("light.white", "off", {"supported_color_modes": ["color_temp"]})

    with patch("custom_components.light_sync_plus.manager.WAKE_STEP_S", 0.02):
        stopper = asyncio.create_task(_turn_off_after_first_step())
        await manager.async_wake_up(["light.white"], minutes=0.2, brightness=100)
        await stopper
    white_calls = [c for c in on if c.data["entity_id"] == "light.white"]
    assert len(white_calls) < 10


async def test_wake_up_service_stop_button_and_entities(hass) -> None:
    entry, _, _ = await _setup(hass)
    wake_binary = _entity_by_suffix(hass, "reveil_actif")
    wake_progress = _entity_by_suffix(hass, "progression_reveil")
    stop_button = _entity_by_suffix(hass, "arreter_reveil")

    assert hass.states.get(wake_binary).state == "off"
    assert hass.states.get(wake_progress).state == "unknown"

    with patch("custom_components.light_sync_plus.manager.WAKE_STEP_S", 60):
        await hass.services.async_call(
            DOMAIN,
            "reveil",
            {"lumieres": ["light.white"], "duree": 10, "luminosite": 80},
            blocking=True,
        )
        await asyncio.sleep(0.02)
        assert hass.states.get(wake_binary).state == "on"
        assert entry.runtime_data.wake_up_active is True

        await hass.services.async_call("button", "press", {"entity_id": stop_button}, blocking=True)
        await hass.async_block_till_done()
        assert hass.states.get(wake_binary).state == "off"
        assert entry.runtime_data.wake_up_active is False


async def test_camera_source_uses_async_get_image_and_multi_color_palette(hass) -> None:
    hass.states.async_set("camera.tv", "streaming", {})
    hass.states.async_set("light.a", "on", {"supported_color_modes": ["rgb"]})
    hass.states.async_set("light.b", "on", {"supported_color_modes": ["rgb"]})
    hass.states.async_set("light.c", "on", {"supported_color_modes": ["rgb"]})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Ambilight",
        data={
            "lights": ["light.a", "light.b", "light.c"],
            "source": "camera.tv",
            CONF_MULTI_COLOR: True,
        },
    )
    entry.add_to_hass(hass)
    on = async_mock_service(hass, "light", "turn_on")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    fake_img = SimpleNamespace(content=_make_three_band_png())
    with patch(
        "custom_components.light_sync_plus.manager.camera.async_get_image",
        new=AsyncMock(return_value=fake_img),
    ) as mock_cam:
        await entry.runtime_data.async_start_sync()
        await hass.async_block_till_done()

    mock_cam.assert_awaited()
    sent_colors = {tuple(c.data["rgb_color"]) for c in on if "rgb_color" in c.data}
    assert len(sent_colors) == 3
    await entry.runtime_data.async_stop_sync()


async def test_slow_cloud_light_catches_up_after_cooldown(hass) -> None:
    reg = er.async_get(hass)
    reg.async_get_or_create("light", "tuya", "cloud_1", suggested_object_id="cloud_lamp")
    hass.states.async_set("light.cloud_lamp", "on", {"supported_color_modes": ["rgb"]})
    hass.states.async_set("light.fast_lamp", "on", {"supported_color_modes": ["rgb"]})
    hass.states.async_set("light.source", "on", {"rgb_color": (255, 0, 0)})

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="CloudTest",
        data={
            "lights": ["light.cloud_lamp", "light.fast_lamp"],
            "source": "light.source",
            "slow_interval": 10,
        },
    )
    entry.add_to_hass(hass)
    on = async_mock_service(hass, "light", "turn_on")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    manager = entry.runtime_data
    with patch("custom_components.light_sync_plus.manager.time.monotonic", return_value=100.0):
        await manager.async_start_sync()
    assert any(
        c.data["entity_id"] == "light.cloud_lamp" and c.data["rgb_color"] == [255, 0, 0] for c in on
    )

    # Color changes 2s later: cloud light is throttled, fast light updates
    on.clear()
    with patch("custom_components.light_sync_plus.manager.time.monotonic", return_value=102.0):
        hass.states.async_set("light.source", "on", {"rgb_color": (0, 0, 255)})
        await hass.async_block_till_done()
    assert any(c.data["entity_id"] == "light.fast_lamp" for c in on)
    assert not any(c.data["entity_id"] == "light.cloud_lamp" for c in on)

    # 12s later, source color has NOT changed again, yet cloud light catches up!
    on.clear()
    with patch("custom_components.light_sync_plus.manager.time.monotonic", return_value=112.0):
        await manager._async_tick()
        await hass.async_block_till_done()
    assert any(
        c.data["entity_id"] == "light.cloud_lamp" and c.data["rgb_color"] == [0, 0, 255] for c in on
    )
    assert not any(c.data["entity_id"] == "light.fast_lamp" for c in on)
    await manager.async_stop_sync()


async def test_image_fetch_security_context_manager_and_retry(hass, caplog) -> None:
    await _setup(hass, source="media_player.tv")
    manager = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    picture = "https://example.test/cover.jpg?token=private-value"

    class FakeContent:
        def __init__(self, chunks: list[bytes]) -> None:
            self._chunks = chunks

        async def iter_chunked(self, _size: int):
            for chunk in self._chunks:
                yield chunk

    class FakeResponse:
        def __init__(self, status: int, chunks: list[bytes] | None = None, headers=None) -> None:
            self.status = status
            self.headers = headers or {}
            self.content = FakeContent(chunks or [])
            self.closed = False

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            self.closed = True
            return False

    resp_403 = FakeResponse(403)
    resp_huge = FakeResponse(200, [b"x" * (MAX_IMAGE_BYTES + 1)])
    resp_ok = FakeResponse(200, [_make_png((0, 200, 0))])

    session = MagicMock()
    session.get = MagicMock(side_effect=[resp_403, RuntimeError(picture), resp_huge, resp_ok])
    with patch(
        "custom_components.light_sync_plus.manager.async_get_clientsession",
        return_value=session,
    ) as get_session:
        with caplog.at_level(DEBUG, logger="custom_components.light_sync_plus.manager"):
            # Disallowed scheme blocked before HTTP call
            assert await manager._async_fetch("file:///etc/passwd") is None
            # NoURLAvailableError handled cleanly
            with patch(
                "custom_components.light_sync_plus.manager.get_url",
                side_effect=NoURLAvailableError,
            ):
                assert await manager._async_fetch("/local/cover.jpg") is None
            # 403 closed properly via context manager
            assert await manager._async_fetch(picture) is None
            assert resp_403.closed is True
            # Exception redacted
            assert await manager._async_fetch(picture) is None
            # Oversized payload rejected
            assert await manager._async_fetch(picture) is None
            # Valid image succeeds
            data = await manager._async_fetch(picture)
            assert data is not None and resp_ok.closed is True

    get_session.assert_called_with(hass)
    assert "Image source HTTP 403" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "private-value" not in caplog.text


async def test_multi_entry_targeting_and_translated_errors(hass) -> None:
    entry1, on, _ = await _setup(hass)
    hass.states.async_set("light.room2", "on", {"supported_color_modes": ["rgb"]})
    entry2 = MockConfigEntry(domain=DOMAIN, title="Room 2", data={"lights": ["light.room2"]})
    entry2.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry2.entry_id)
    await hass.async_block_till_done()

    on.clear()
    await hass.services.async_call(
        DOMAIN,
        "appliquer_ambiance",
        {"ambiance": "neon", "config_entry_id": entry2.entry_id},
        blocking=True,
    )
    assert entry2.runtime_data.ambiance == "neon"
    assert entry1.runtime_data.ambiance != "neon"

    with pytest.raises(ServiceValidationError) as err_info:
        await hass.services.async_call(
            DOMAIN, "appliquer_ambiance", {"ambiance": "does_not_exist"}, blocking=True
        )
    assert err_info.value.translation_domain == DOMAIN
    assert err_info.value.translation_key == "unknown_ambiance"

    with pytest.raises(ServiceValidationError) as err_entry:
        await hass.services.async_call(
            DOMAIN,
            "arreter_reveil",
            {"config_entry_id": "non_existent_entry"},
            blocking=True,
        )
    assert err_entry.value.translation_domain == DOMAIN
    assert err_entry.value.translation_key == "entry_not_found"


async def test_fade_out_lowers_then_turns_off(hass) -> None:
    _, on, _ = await _setup(hass)
    on.clear()
    manager = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    attrs = {"supported_color_modes": ["color_temp"], "brightness": 204}
    hass.states.async_set("light.white", "on", attrs)
    with (
        patch("custom_components.light_sync_plus.manager.WAKE_STEP_S", 0.01),
        patch.object(manager, "_turn_off", AsyncMock()) as off,
    ):
        await manager.async_fade_out(["light.white", "light.eteinte"], minutes=0.001)
    levels = [c.data["brightness_pct"] for c in on if c.data["entity_id"] == "light.white"]
    assert levels == sorted(levels, reverse=True) and levels[0] < 80
    off.assert_awaited_once_with("light.white")


async def test_fade_out_service_defaults_to_entry_lights(hass) -> None:
    entry, _, off = await _setup(hass)
    manager = entry.runtime_data
    # Unrelated light that is ON in Home Assistant but not configured in the integration
    hass.states.async_set("light.unrelated", "on", {"supported_color_modes": ["rgb"]})
    # Keep only light.white ON among configured lights
    for entity_id in ("light.hue", "light.plafond", "light.govee"):
        hass.states.async_set(entity_id, "off", {"supported_color_modes": ["rgb"]})
    hass.states.async_set(
        "light.white", "on", {"supported_color_modes": ["color_temp"], "brightness": 200}
    )

    with patch.object(manager, "async_start_fade_out", AsyncMock()) as start_fade:
        await hass.services.async_call(DOMAIN, "extinction_douce", {"duree": 5}, blocking=True)
        start_fade.assert_awaited_once_with(None, 5.0)

    off.clear()
    with patch("custom_components.light_sync_plus.manager.WAKE_STEP_S", 0.01):
        await manager.async_fade_out(None, minutes=0.001)

    turned_off = {c.data["entity_id"] for c in off}
    assert turned_off == {"light.white"}
    assert "light.unrelated" not in turned_off
