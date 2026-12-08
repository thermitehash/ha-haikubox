"""Diagnostics: the box's serial and name are left out."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_SERIAL
from .coordinator import HaikuboxConfigEntry

TO_REDACT = {CONF_SERIAL}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HaikuboxConfigEntry
) -> dict[str, Any]:
    """Return settings, counts and the poll state, without identifiers."""
    coordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "box": {"time_zone": coordinator.info.tz},
        "last_update_success": coordinator.last_update_success,
        "update_interval_s": coordinator.update_interval.total_seconds()
        if coordinator.update_interval
        else None,
        "poll": {
            "species_today": len(data.today) if data else None,
            "species_this_year": len(data.year) if data else None,
            "has_last_detection": bool(data and data.last),
            "events_last_poll": len(data.events) if data else None,
        },
        "known_species": coordinator.known_species,
    }
