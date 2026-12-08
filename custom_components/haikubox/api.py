"""Client for Haikubox's public REST API (https://api.haikubox.com/docs).

The API is read-only and needs no key: a box is addressed by its serial
code. Haikubox offers no local (LAN) interface, so this is the only way to
read a box's detections.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
import re
from typing import Any

import aiohttp

from .const import API_BASE, MAX_LOOKBACK_HOURS

TIMEOUT = aiohttp.ClientTimeout(total=30)

# A serial is the box's hex id; a share link ends in /listen/<serial>.
_SERIAL = re.compile(r"^[0-9A-Za-z]{6,32}$")
_LINK = re.compile(r"/listen/([0-9A-Za-z]{6,32})(?:[/?#]|$)")


class HaikuboxError(Exception):
    """The API could not be reached or answered unexpectedly."""


class HaikuboxNotFound(HaikuboxError):
    """No Haikubox has this serial."""


def parse_serial(value: str) -> str | None:
    """Return the serial from a serial or a share link, or None."""
    value = value.strip()
    if match := _LINK.search(value):
        return match.group(1)
    if _SERIAL.match(value):
        return value
    return None


@dataclass(frozen=True, slots=True)
class BoxInfo:
    """A Haikubox's name and time zone."""

    serial: str
    name: str
    tz: str | None


@dataclass(frozen=True, slots=True)
class Detection:
    """One detection of a bird."""

    common_name: str
    scientific_name: str | None
    species_code: str | None
    detected_at: datetime

    @property
    def key(self) -> tuple[str, str]:
        """Identity for de-duplication."""
        return (self.detected_at.isoformat(), self.species_code or self.common_name)


@dataclass(frozen=True, slots=True)
class SpeciesCount:
    """A species and how many times it was heard."""

    bird: str
    count: int


def _parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _detection(raw: dict[str, Any]) -> Detection | None:
    name = raw.get("cn")
    when = raw.get("dt")
    if not isinstance(name, str) or not isinstance(when, str):
        return None
    try:
        detected_at = _parse_time(when)
    except ValueError:
        return None
    return Detection(
        common_name=name,
        scientific_name=raw.get("sn"),
        species_code=raw.get("spCode"),
        detected_at=detected_at,
    )


def _counts(raw: Any) -> list[SpeciesCount]:
    if not isinstance(raw, list):
        raise HaikuboxError("Unexpected count format")
    out = [
        SpeciesCount(bird=row["bird"], count=int(row["count"]))
        for row in raw
        if isinstance(row, dict) and isinstance(row.get("bird"), str)
    ]
    return sorted(out, key=lambda c: (-c.count, c.bird))


class HaikuboxClient:
    """Read one Haikubox from the cloud API."""

    def __init__(self, session: aiohttp.ClientSession, serial: str) -> None:
        """Bind the client to a box."""
        self._session = session
        self.serial = serial

    async def _get(
        self, path: str, params: dict[str, str] | None = None
    ) -> tuple[int, Any]:
        url = f"{API_BASE}/haikubox/{self.serial}{path}"
        try:
            async with self._session.get(url, params=params, timeout=TIMEOUT) as resp:
                if resp.status == 404:
                    return 404, await resp.text()
                if resp.status != 200:
                    raise HaikuboxError(f"HTTP {resp.status}")
                return 200, await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise HaikuboxError(str(err) or type(err).__name__) from err

    async def info(self) -> BoxInfo:
        """Return the box's name and time zone."""
        status, data = await self._get("")
        if status == 404 or not isinstance(data, dict) or not data.get("id"):
            raise HaikuboxNotFound(self.serial)
        return BoxInfo(
            serial=self.serial,
            name=str(data.get("haikuboxName") or "Haikubox"),
            tz=data.get("tz"),
        )

    async def detections(self, hours: int) -> list[Detection]:
        """Return a sample of recent detections, oldest first.

        Haikubox returns up to 5 detections per species in the window, so
        every species heard in it appears at least once.
        """
        hours = max(1, min(MAX_LOOKBACK_HOURS, hours))
        status, data = await self._get("/detections", {"hours": str(hours)})
        if status == 404:
            return []
        if not isinstance(data, dict):
            raise HaikuboxError("Unexpected detections format")
        found = [d for raw in data.get("detections") or [] if (d := _detection(raw))]
        return sorted(found, key=lambda d: d.detected_at)

    async def daily_count(self, day: date) -> list[SpeciesCount]:
        """Return per-species counts for one day (box's own day)."""
        status, data = await self._get("/daily-count", {"date": day.isoformat()})
        return [] if status == 404 else _counts(data)

    async def yearly_count(self, year: int) -> list[SpeciesCount]:
        """Return the year's top 75 species."""
        status, data = await self._get("/yearly-count", {"year": str(year)})
        return [] if status == 404 else _counts(data)
