import io

from PIL import Image
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.light_sync_plus.color import dominant_color
from custom_components.light_sync_plus.const import DOMAIN


def test_dominant_color_prefers_saturated():
    img = Image.new("RGB", (100, 100), (10, 10, 10))
    for x in range(40):
        for y in range(100):
            img.putpixel((x, y), (200, 30, 30))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    rgb, _ = dominant_color(buf.getvalue())
    assert rgb[0] > 200 and rgb[1] < 60 and rgb[2] < 60


async def _setup(hass, source="light.source"):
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
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Synchro",
        data={
            "lights": ["light.hue", "light.white", "light.off", "light.plafond", "light.govee"],
            "source": source,
        },
    )
    entry.add_to_hass(hass)
    on = async_mock_service(hass, "light", "turn_on")
    off = async_mock_service(hass, "light", "turn_off")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry, on, off


async def test_entities_created(hass):
    await _setup(hass)
    assert hass.states.get("switch.synchro_synchro_ecran") is not None or any(
        s.entity_id.startswith("switch.") for s in hass.states.async_all("switch")
    )
    assert len(hass.states.async_all("select")) == 1
    assert len(hass.states.async_all("number")) == 1
    assert len(hass.states.async_all("sensor")) == 1


async def test_screen_sync(hass):
    _, on, _ = await _setup(hass)
    switch = hass.states.async_all("switch")[0].entity_id
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.govee"]["effect"] == "Video: Movie"  # mode natif
    assert by["light.hue"]["rgb_color"] == [0, 0, 255]
    assert by["light.white"]["color_temp_kelvin"] == 5000
    assert "light.off" not in by  # seulement les lumières allumées
    assert hass.states.get(switch).state == "on"
    sensor = hass.states.async_all("sensor")[0]
    assert sensor.state == "#0000FF"

    # changement de couleur de la source -> suivi, Govee laissé en natif
    on.clear()
    hass.states.async_set("light.source", "on", {"rgb_color": (255, 0, 0)})
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.hue"]["rgb_color"] == [255, 0, 0]
    assert "light.govee" not in by

    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)
    assert hass.states.get(switch).state == "off"


async def test_ambiance(hass):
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
    assert any(c.data["entity_id"] == "light.plafond" for c in off)  # plafond éteint
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.govee"]["effect"] == "Video: Movie"
    assert hass.states.get(select).state == "cinema"


async def test_sync_color_service(hass):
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


async def test_unload(hass):
    entry, _, _ = await _setup(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_custom_ambiance_saved_and_applied(hass):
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


async def test_auto_sync_follows_player(hass):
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
    switch = hass.states.async_all("switch")[0].entity_id
    assert hass.states.get(switch).state == "off"
    hass.states.async_set("media_player.tv", "playing", {})
    await hass.async_block_till_done()
    assert hass.states.get(switch).state == "on"
    hass.states.async_set("media_player.tv", "off", {})
    await hass.async_block_till_done()
    assert hass.states.get(switch).state == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_flash_then_restore(hass):
    from unittest.mock import patch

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
        await hass.services.async_call(
            DOMAIN,
            "alerte_lumineuse",
            {"clignotements": 2, "lumieres": ["light.hue"]},
            blocking=True,
        )
    hue_on = [c.data for c in on if c.data["entity_id"] == "light.hue"]
    assert [d.get("rgb_color") for d in hue_on[:2]] == [[255, 0, 0], [255, 0, 0]]
    # Dernier appel : l'état d'avant est remis.
    assert hue_on[-1]["color_temp_kelvin"] == 3000
    assert hue_on[-1]["brightness"] == 90
    assert len([c for c in off if c.data["entity_id"] == "light.hue"]) == 2


async def test_circadian_switch(hass):
    from custom_components.light_sync_plus.manager import LightSyncManager

    assert LightSyncManager.circadian_kelvin(-10, 23) == 2200
    assert LightSyncManager.circadian_kelvin(40, 12) == 5000
    assert 2200 < LightSyncManager.circadian_kelvin(10, 18) < 5000

    _, on, _ = await _setup(hass)
    hass.states.async_set("sun.sun", "above_horizon", {"elevation": 45})
    from homeassistant.helpers import entity_registry as er

    switch = next(
        e.entity_id
        for e in er.async_get(hass).entities.values()
        if e.unique_id.endswith("lumiere_selon_heure")
    )
    on.clear()
    await hass.services.async_call("switch", "turn_on", {"entity_id": switch}, blocking=True)
    await hass.async_block_till_done()
    by = {c.data["entity_id"]: c.data for c in on}
    assert by["light.white"]["color_temp_kelvin"] == 5000
    assert "brightness_pct" not in by["light.white"]
    assert "light.govee" not in by or "effect" not in by["light.govee"]
    assert hass.states.get(switch).attributes["temperature_kelvin"] == 5000
    await hass.services.async_call("switch", "turn_off", {"entity_id": switch}, blocking=True)


async def test_wake_up(hass):
    from unittest.mock import patch

    _, on, _ = await _setup(hass)
    on.clear()
    manager = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    with patch("custom_components.light_sync_plus.manager.WAKE_STEP_S", 0.01):
        await manager.async_wake_up(["light.white"], minutes=0.05, brightness=60)
    levels = [c.data["brightness_pct"] for c in on if c.data["entity_id"] == "light.white"]
    assert levels == sorted(levels)
    assert levels[-1] == 60


async def test_image_fetch_redacts_url_and_keeps_tls_verification(hass, caplog):
    from logging import DEBUG
    from unittest.mock import MagicMock, patch

    await _setup(hass)
    manager = hass.config_entries.async_entries(DOMAIN)[0].runtime_data
    picture = "https://example.test/cover.jpg?token=private-value"

    class Response:
        status = 403

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

    session = MagicMock()
    session.get.return_value = Response()
    with patch(
        "custom_components.light_sync_plus.manager.async_get_clientsession",
        return_value=session,
    ) as get_session:
        with caplog.at_level(DEBUG, logger="custom_components.light_sync_plus.manager"):
            assert await manager._async_fetch(picture) is None
            session.get.side_effect = RuntimeError(picture)
            assert await manager._async_fetch(picture) is None

    get_session.assert_called_with(hass)
    assert session.get.call_count == 2
    assert "Image source HTTP 403" in caplog.text
    assert "RuntimeError" in caplog.text
    assert "private-value" not in caplog.text
