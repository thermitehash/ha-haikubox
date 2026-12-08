"""Polls one Haikubox and works out which detections are news."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging
import math
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import BoxInfo, Detection, HaikuboxClient, HaikuboxError, SpeciesCount
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_DETECTED,
    EVENT_FIRST_TODAY,
    EVENT_NEW_SPECIES,
    MAX_EVENTS_PER_POLL,
    MAX_LOOKBACK_HOURS,
    STORAGE_VERSION,
    YEARLY_REFRESH,
)

_LOGGER = logging.getLogger(__name__)

type HaikuboxConfigEntry = ConfigEntry[HaikuboxCoordinator]


@dataclass(slots=True)
class BirdEvent:
    """A detection to announce, with how new it is."""

    event_type: str
    detection: Detection


@dataclass(slots=True)
class HaikuboxData:
    """What the entities show after a poll."""

    last: Detection | None
    day: date
    today: list[SpeciesCount]
    year: list[SpeciesCount]
    events: list[BirdEvent] = field(default_factory=list)


def _detection_to_dict(d: Detection) -> dict[str, Any]:
    return {
        "cn": d.common_name,
        "sn": d.scientific_name,
        "spCode": d.species_code,
        "dt": d.detected_at.isoformat(),
    }


def _detection_from_dict(raw: dict[str, Any] | None) -> Detection | None:
    if not raw:
        return None
    try:
        return Detection(
            common_name=raw["cn"],
            scientific_name=raw.get("sn"),
            species_code=raw.get("spCode"),
            detected_at=datetime.fromisoformat(raw["dt"]),
        )
    except KeyError, TypeError, ValueError:
        return None


class HaikuboxCoordinator(DataUpdateCoordinator[HaikuboxData]):
    """Fetch detections and counts, and keep what's needed across restarts."""

    config_entry: HaikuboxConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: HaikuboxConfigEntry,
        client: HaikuboxClient,
        info: BoxInfo,
    ) -> None:
        """Set up polling at the configured interval."""
        minutes = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {info.name}",
            update_interval=timedelta(minutes=minutes),
        )
        self.client = client
        self.info = info
        self.tz = dt_util.get_time_zone(info.tz) if info.tz else None
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._loaded = False
        self._state: dict[str, Any] = {}
        self._year: list[SpeciesCount] = []
        self._year_key: int | None = None
        self._year_read: datetime | None = None

    # -- helpers -----------------------------------------------------------

    def local_date(self, when: datetime) -> date:
        """Return the box's calendar date for a moment (HA's zone if it has none)."""
        return (
            dt_util.as_local(when).date()
            if self.tz is None
            else when.astimezone(self.tz).date()
        )

    def _lookback_hours(self, now: datetime, watermark: datetime | None) -> int:
        if watermark is None:
            return 8
        gap = (now - watermark).total_seconds() / 3600
        return max(1, min(MAX_LOOKBACK_HOURS, math.ceil(gap) + 1))

    async def _read_year(self, now: datetime, year: int) -> list[SpeciesCount]:
        fresh = (
            self._year_key == year
            and self._year_read is not None
            and (now - self._year_read).total_seconds() < YEARLY_REFRESH
        )
        if not fresh:
            self._year = await self.client.yearly_count(year)
            self._year_key = year
            self._year_read = now
        return self._year

    # -- polling -----------------------------------------------------------

    async def _async_update_data(self) -> HaikuboxData:
        if not self._loaded:
            self._state = await self.store.async_load() or {}
            self._loaded = True
        now = dt_util.utcnow()
        today = self.local_date(now)
        state = self._state
        watermark = (
            datetime.fromisoformat(state["watermark"])
            if state.get("watermark")
            else None
        )
        try:
            detections = await self.client.detections(
                self._lookback_hours(now, watermark)
            )
            day_counts = await self.client.daily_count(today)
            year_counts = await self._read_year(now, today.year)
            first_run = "known" not in state
            if first_run:
                # Seed "known species" so existing birds don't all look new.
                last_year = await self.client.yearly_count(today.year - 1)
        except HaikuboxError as err:
            raise UpdateFailed(f"Couldn't read Haikubox: {err}") from err

        known: set[str] = set(state.get("known", []))
        seen_day = state.get("seen_day")
        seen_today: set[str] = set(state.get("seen_today", []))
        events: list[BirdEvent] = []
        last = _detection_from_dict(state.get("last"))

        if first_run:
            known |= {c.bird for c in year_counts} | {c.bird for c in last_year}
            known |= {d.common_name for d in detections}
            seen_day = today.isoformat()
            seen_today = {c.bird for c in day_counts}
            if detections:
                last = detections[-1]
        else:
            wm_keys = {tuple(k) for k in state.get("watermark_keys", [])}
            new = [
                d
                for d in detections
                if watermark is None
                or d.detected_at > watermark
                or (d.detected_at == watermark and d.key not in wm_keys)
            ]
            for d in new:
                d_day = self.local_date(d.detected_at).isoformat()
                if seen_day is None or d_day > seen_day:
                    seen_day, seen_today = d_day, set()
                if d.common_name not in known:
                    kind = EVENT_NEW_SPECIES
                elif d_day == seen_day and d.common_name not in seen_today:
                    kind = EVENT_FIRST_TODAY
                else:
                    kind = EVENT_DETECTED
                known.add(d.common_name)
                if d_day == seen_day:
                    seen_today.add(d.common_name)
                events.append(BirdEvent(kind, d))
                last = d
            events = _trim(events)

        if seen_day is None or today.isoformat() > seen_day:
            seen_day, seen_today = today.isoformat(), set()

        if detections:
            newest = detections[-1].detected_at
            if watermark is None or newest >= watermark:
                state["watermark"] = newest.isoformat()
                state["watermark_keys"] = [
                    list(d.key) for d in detections if d.detected_at == newest
                ]
        state["known"] = sorted(known)
        state["seen_day"] = seen_day
        state["seen_today"] = sorted(seen_today)
        state["last"] = _detection_to_dict(last) if last else None
        self.store.async_delay_save(lambda: self._state, 10)

        return HaikuboxData(
            last=last, day=today, today=day_counts, year=year_counts, events=events
        )

    async def async_flush(self) -> None:
        """Write the saved state now (on unload)."""
        if self._loaded:
            await self.store.async_save(self._state)

    @property
    def known_species(self) -> int:
        """How many species this box has heard, as far as we know."""
        return len(self._state.get("known", []))


def _trim(events: list[BirdEvent]) -> list[BirdEvent]:
    """Keep every new species and first-of-day event; cap plain detections."""
    if len(events) <= MAX_EVENTS_PER_POLL:
        return events
    important = [e for e in events if e.event_type != EVENT_DETECTED]
    room = max(0, MAX_EVENTS_PER_POLL - len(important))
    plain = (
        [e for e in events if e.event_type == EVENT_DETECTED][-room:] if room else []
    )
    keep = {id(e) for e in important + plain}
    return [e for e in events if id(e) in keep]
