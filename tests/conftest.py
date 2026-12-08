"""Fixtures: a fake Haikubox served through aioclient_mock."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime
from typing import Any

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.haikubox.const import CONF_SERIAL, DOMAIN

# Not a real box.
SERIAL = "00000000ABC123"
BASE = f"https://api.haikubox.com/haikubox/{SERIAL}"
NOW = "2026-06-01T15:00:00+00:00"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Enable custom integrations in all tests."""


def det(cn: str, dt: str, code: str | None = None) -> dict[str, Any]:
    """A detection as the API returns it."""
    return {
        "sn": f"{cn} sci",
        "cn": cn,
        "dt": dt,
        "spCode": code or cn.lower().replace(" ", "")[:6],
        "wav": "https://example.invalid/clip.wav?sig=x",
        "offset": 1.5,
    }


class FakeBox:
    """What the fake API answers; tests change these between polls."""

    def __init__(self) -> None:
        self.info: Any = {
            "haikuboxName": "Test Box",
            "id": SERIAL,
            "tz": "America/New_York",
        }
        self.detections: list[dict[str, Any]] = []
        self.daily: list[dict[str, Any]] | None = []
        self.yearly: dict[int, list[dict[str, Any]]] = {}
        self.status = 200

    def register(self, mock: AiohttpClientMocker) -> None:
        mock.clear_requests()
        if self.status != 200:
            for path in ("", "/detections", "/daily-count", "/yearly-count"):
                mock.get(f"{BASE}{path}", status=self.status)
            return
        mock.get(BASE, json=self.info)
        mock.get(
            f"{BASE}/detections",
            json={**self.info, "detections": list(reversed(self.detections))},
        )
        if self.daily:
            mock.get(f"{BASE}/daily-count", json=self.daily)
        else:
            mock.get(
                f"{BASE}/daily-count", status=404, text="No detections for this date."
            )
        for year in (2025, 2026):
            rows = self.yearly.get(year)
            if rows:
                mock.get(f"{BASE}/yearly-count", params={"year": str(year)}, json=rows)
            else:
                mock.get(
                    f"{BASE}/yearly-count",
                    params={"year": str(year)},
                    status=404,
                    text="No detections for this date.",
                )


@pytest.fixture
def box(aioclient_mock: AiohttpClientMocker) -> FakeBox:
    """A fake box, registered with the HTTP mock."""
    fake = FakeBox()
    fake.register(aioclient_mock)
    return fake


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """A config entry for the fake box."""
    e = MockConfigEntry(
        domain=DOMAIN,
        title="Test Box",
        unique_id=SERIAL.lower(),
        data={CONF_SERIAL: SERIAL},
    )
    e.add_to_hass(hass)
    return e


@pytest.fixture
def frozen(freezer: FrozenDateTimeFactory) -> Generator[FrozenDateTimeFactory]:
    """Pin the clock."""
    freezer.move_to(datetime.fromisoformat(NOW))
    yield freezer
