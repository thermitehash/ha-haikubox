from datetime import date

import pytest
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.haikubox.api import (
    HaikuboxClient,
    HaikuboxError,
    HaikuboxNotFound,
    parse_serial,
)

from .conftest import BASE, SERIAL, det


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("1000000066e59043", "1000000066e59043"),
        ("  ABCDEF123456 ", "ABCDEF123456"),
        ("https://birds.haikubox.com/listen/ABCDEF123456", "ABCDEF123456"),
        ("https://birds.haikubox.com/listen/ABCDEF123456/?x=1", "ABCDEF123456"),
        ("birds.haikubox.com/listen/ABCDEF123456", "ABCDEF123456"),
        ("not a serial!", None),
        ("abc", None),
        ("https://birds.haikubox.com/", None),
    ],
)
def test_parse_serial(value: str, expected: str | None) -> None:
    assert parse_serial(value) == expected


async def test_client_reads_everything(
    aioclient_mock: AiohttpClientMocker, hass
) -> None:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    aioclient_mock.get(BASE, json={"haikuboxName": "Box", "id": SERIAL, "tz": "UTC"})
    aioclient_mock.get(
        f"{BASE}/detections",
        json={
            "detections": [
                det("Blue Jay", "2026-06-01T14:10:06.500000Z"),
                det("American Crow", "2026-06-01T14:09:40Z"),
                {"cn": "Broken", "dt": "not a time"},
                {"oops": 1},
            ]
        },
    )
    aioclient_mock.get(
        f"{BASE}/daily-count",
        json=[
            {"bird": "B", "count": 2},
            {"bird": "A", "count": 2},
            {"bird": "C", "count": 9},
        ],
    )
    aioclient_mock.get(
        f"{BASE}/yearly-count", status=404, text="No detections for this date."
    )
    client = HaikuboxClient(async_get_clientsession(hass), SERIAL)

    info = await client.info()
    assert (info.name, info.tz) == ("Box", "UTC")
    found = await client.detections(48)
    assert [d.common_name for d in found] == ["American Crow", "Blue Jay"]
    assert found[1].species_code == "blueja"
    assert aioclient_mock.mock_calls[1][1].query["hours"] == "24"
    counts = await client.daily_count(date(2026, 6, 1))
    assert [c.bird for c in counts] == ["C", "A", "B"]
    assert await client.yearly_count(2026) == []


async def test_client_errors(aioclient_mock: AiohttpClientMocker, hass) -> None:
    from homeassistant.helpers.aiohttp_client import async_get_clientsession

    client = HaikuboxClient(async_get_clientsession(hass), SERIAL)
    aioclient_mock.get(BASE, status=404, text="Not found")
    with pytest.raises(HaikuboxNotFound):
        await client.info()
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE, status=429)
    with pytest.raises(HaikuboxError):
        await client.info()
    aioclient_mock.clear_requests()
    aioclient_mock.get(BASE, exc=TimeoutError())
    with pytest.raises(HaikuboxError):
        await client.info()
    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/daily-count", json={"not": "a list"})
    with pytest.raises(HaikuboxError):
        await client.daily_count(date(2026, 6, 1))
