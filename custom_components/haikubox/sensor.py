"""Sensors: last bird heard, today's and this year's counts."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import HaikuboxConfigEntry, HaikuboxCoordinator, HaikuboxData
from .entity import HaikuboxEntity

PARALLEL_UPDATES = 0

# Long lists stay out of the recorder's database.
LIST_ATTRS = frozenset({"species"})


def _species(counts: list[Any], limit: int | None = None) -> list[dict[str, Any]]:
    rows = counts if limit is None else counts[:limit]
    return [{"bird": c.bird, "count": c.count} for c in rows]


def _last_attrs(data: HaikuboxData) -> dict[str, Any]:
    d = data.last
    if d is None:
        return {}
    return {
        "scientific_name": d.scientific_name,
        "species_code": d.species_code,
        "detected_at": d.detected_at.isoformat(),
    }


@dataclass(frozen=True, kw_only=True)
class HaikuboxSensorDescription(SensorEntityDescription):
    """How to read one sensor from the poll."""

    value: Callable[[HaikuboxData], str | int | datetime | None]
    attrs: Callable[[HaikuboxData], dict[str, Any]] = lambda _: {}


SENSORS: tuple[HaikuboxSensorDescription, ...] = (
    HaikuboxSensorDescription(
        key="last_bird",
        value=lambda d: d.last.common_name if d.last else None,
        attrs=_last_attrs,
    ),
    HaikuboxSensorDescription(
        key="last_heard",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda d: d.last.detected_at if d.last else None,
    ),
    HaikuboxSensorDescription(
        key="species_today",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: len(d.today),
        attrs=lambda d: {"date": d.day.isoformat(), "species": _species(d.today)},
    ),
    HaikuboxSensorDescription(
        key="detections_today",
        state_class=SensorStateClass.TOTAL_INCREASING,
        value=lambda d: sum(c.count for c in d.today),
        attrs=lambda d: {"date": d.day.isoformat()},
    ),
    HaikuboxSensorDescription(
        key="top_bird_today",
        value=lambda d: d.today[0].bird if d.today else None,
        attrs=lambda d: {"count": d.today[0].count} if d.today else {},
    ),
    HaikuboxSensorDescription(
        key="species_this_year",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda d: len(d.year),
        # Haikubox lists at most the year's top 75 species.
        attrs=lambda d: {"species": _species(d.year), "capped_at": 75},
    ),
    HaikuboxSensorDescription(
        key="top_bird_this_year",
        value=lambda d: d.year[0].bird if d.year else None,
        attrs=lambda d: {"count": d.year[0].count} if d.year else {},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HaikuboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the box's sensors."""
    coordinator = entry.runtime_data
    async_add_entities(HaikuboxSensor(coordinator, desc) for desc in SENSORS)


class HaikuboxSensor(HaikuboxEntity, SensorEntity):
    """A value read from the latest poll."""

    entity_description: HaikuboxSensorDescription
    _unrecorded_attributes = LIST_ATTRS

    def __init__(
        self, coordinator: HaikuboxCoordinator, desc: HaikuboxSensorDescription
    ) -> None:
        """Bind the description."""
        super().__init__(coordinator, desc.key)
        self.entity_description = desc

    @property
    def native_value(self) -> str | int | datetime | None:
        """The sensor's value."""
        return self.entity_description.value(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Details for automations and cards."""
        return self.entity_description.attrs(self.coordinator.data)
