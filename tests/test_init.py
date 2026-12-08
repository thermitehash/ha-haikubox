from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Event, HomeAssistant
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.components.diagnostics import (
    get_diagnostics_for_config_entry,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.haikubox.const import DOMAIN

from .conftest import SERIAL, FakeBox, det

EVENT = "event.test_box_bird_heard"


async def _setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def _poll(
    hass: HomeAssistant,
    freezer: FrozenDateTimeFactory,
    box: FakeBox,
    mock: AiohttpClientMocker,
    minutes: int = 5,
) -> None:
    box.register(mock)
    freezer.tick(timedelta(minutes=minutes))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()


def _collect(hass: HomeAssistant) -> list[dict[str, Any]]:
    seen: list[dict[str, Any]] = []

    def _on(event: Event) -> None:
        seen.append(dict(event.data))

    hass.bus.async_listen(f"{DOMAIN}_bird", _on)
    return seen


async def test_sensors_after_setup(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    aioclient_mock: AiohttpClientMocker,
    frozen: FrozenDateTimeFactory,
) -> None:
    box.detections = [
        det("American Crow", "2026-06-01T14:09:40Z"),
        det("Blue Jay", "2026-06-01T14:10:06.500000Z"),
    ]
    box.daily = [
        {"bird": "Northern Cardinal", "count": 47},
        {"bird": "American Crow", "count": 45},
        {"bird": "Blue Jay", "count": 3},
    ]
    box.yearly = {2026: [{"bird": "Northern Cardinal", "count": 93125}]}
    box.register(aioclient_mock)
    await _setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    last = hass.states.get("sensor.test_box_last_bird")
    assert last.state == "Blue Jay"
    assert last.attributes["species_code"] == "blueja"
    assert last.attributes["scientific_name"] == "Blue Jay sci"
    assert "wav" not in last.attributes
    assert (
        hass.states.get("sensor.test_box_last_heard").state
        == "2026-06-01T14:10:06+00:00"
    )
    today = hass.states.get("sensor.test_box_species_today")
    assert today.state == "3"
    assert today.attributes["date"] == "2026-06-01"
    assert today.attributes["species"][0] == {"bird": "Northern Cardinal", "count": 47}
    assert hass.states.get("sensor.test_box_detections_today").state == "95"
    assert (
        hass.states.get("sensor.test_box_top_bird_today").state == "Northern Cardinal"
    )
    assert hass.states.get("sensor.test_box_species_this_year").state == "1"
    assert (
        hass.states.get("sensor.test_box_top_bird_this_year").state
        == "Northern Cardinal"
    )
    # Nothing is announced for birds heard before the integration was added.
    assert hass.states.get(EVENT).state == "unknown"


async def test_event_types(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    aioclient_mock: AiohttpClientMocker,
    frozen: FrozenDateTimeFactory,
) -> None:
    box.detections = [det("American Crow", "2026-06-01T14:00:00Z")]
    box.daily = [{"bird": "American Crow", "count": 1}]
    box.yearly = {2025: [{"bird": "Blue Jay", "count": 10}]}
    box.register(aioclient_mock)
    await _setup(hass, entry)
    seen = _collect(hass)

    box.detections += [
        det("American Crow", "2026-06-01T14:58:00Z"),  # already heard today
        det("Blue Jay", "2026-06-01T14:59:00Z"),  # known, first today
        det("Cedar Waxwing", "2026-06-01T14:59:30Z"),  # never heard before
    ]
    await _poll(hass, frozen, box, aioclient_mock)
    assert [(e["common_name"], e["type"]) for e in seen] == [
        ("American Crow", "detected"),
        ("Blue Jay", "first_today"),
        ("Cedar Waxwing", "new_species"),
    ]
    state = hass.states.get(EVENT)
    assert state.attributes["event_type"] == "new_species"
    assert state.attributes["common_name"] == "Cedar Waxwing"
    assert hass.states.get("sensor.test_box_last_bird").state == "Cedar Waxwing"

    # The same detections returned again are not announced twice.
    seen.clear()
    await _poll(hass, frozen, box, aioclient_mock)
    assert seen == []

    # Next local day (box is in New York): Blue Jay is first-of-day again.
    box.detections = [det("Blue Jay", "2026-06-02T05:00:00Z")]
    await _poll(hass, frozen, box, aioclient_mock, minutes=60 * 14)
    assert [(e["common_name"], e["type"]) for e in seen] == [
        ("Blue Jay", "first_today")
    ]
    # Lookback covers the gap since the last detection.
    assert aioclient_mock.mock_calls[0][1].query["hours"] == "16"


async def test_state_survives_restart(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    aioclient_mock: AiohttpClientMocker,
    frozen: FrozenDateTimeFactory,
) -> None:
    box.detections = [det("American Crow", "2026-06-01T14:00:00Z")]
    box.register(aioclient_mock)
    await _setup(hass, entry)
    box.detections.append(det("Cedar Waxwing", "2026-06-01T14:30:00Z"))
    await _poll(hass, frozen, box, aioclient_mock)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    seen = _collect(hass)
    box.detections.append(det("Cedar Waxwing", "2026-06-01T14:59:00Z"))
    await _poll(hass, frozen, box, aioclient_mock)
    # Known after the reload, and already heard today.
    assert [(e["common_name"], e["type"]) for e in seen] == [
        ("Cedar Waxwing", "detected")
    ]
    assert hass.states.get("sensor.test_box_last_bird").state == "Cedar Waxwing"


async def test_flood_is_trimmed(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    aioclient_mock: AiohttpClientMocker,
    frozen: FrozenDateTimeFactory,
) -> None:
    box.detections = [det("American Crow", "2026-06-01T10:00:00Z")]
    box.register(aioclient_mock)
    await _setup(hass, entry)
    seen = _collect(hass)
    box.detections += [
        det("American Crow", f"2026-06-01T14:{m:02d}:00Z") for m in range(40)
    ] + [det("Cedar Waxwing", "2026-06-01T14:01:30Z")]
    await _poll(hass, frozen, box, aioclient_mock)
    assert len(seen) == 25
    assert ("Cedar Waxwing", "new_species") in [
        (e["common_name"], e["type"]) for e in seen
    ]


async def test_api_down(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    aioclient_mock: AiohttpClientMocker,
    frozen: FrozenDateTimeFactory,
) -> None:
    await _setup(hass, entry)
    box.status = 503
    await _poll(hass, frozen, box, aioclient_mock)
    assert hass.states.get("sensor.test_box_species_today").state == "unavailable"
    box.status = 200
    await _poll(hass, frozen, box, aioclient_mock)
    assert hass.states.get("sensor.test_box_species_today").state == "0"


async def test_not_ready_and_unload(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    box.status = 503
    box.register(aioclient_mock)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    box.status = 200
    box.register(aioclient_mock)
    assert await hass.config_entries.async_reload(entry.entry_id)
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_remove(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_diagnostics_redact(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    box: FakeBox,
    hass_client,
) -> None:
    await _setup(hass, entry)
    diag = await get_diagnostics_for_config_entry(hass, hass_client, entry)
    text = repr(diag)
    assert SERIAL not in text
    assert SERIAL.lower() not in text
    assert "Test Box" not in text
    assert diag["entry"]["data"]["serial"] == "**REDACTED**"
    assert diag["poll"]["species_today"] == 0
