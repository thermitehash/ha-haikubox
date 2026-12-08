"""Event entity: fires for each bird the box hears."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DOMAIN, EVENT_TYPES
from .coordinator import HaikuboxConfigEntry, HaikuboxCoordinator
from .entity import HaikuboxEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HaikuboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the bird event entity."""
    async_add_entities([HaikuboxBirdEvent(entry.runtime_data)])


class HaikuboxBirdEvent(HaikuboxEntity, EventEntity):
    """`detected`, `first_today` (first of a species today) or `new_species`."""

    _attr_event_types = EVENT_TYPES

    def __init__(self, coordinator: HaikuboxCoordinator) -> None:
        """Create the entity."""
        super().__init__(coordinator, "bird")

    @callback
    def _handle_coordinator_update(self) -> None:
        for event in self.coordinator.data.events:
            d = event.detection
            data = {
                "common_name": d.common_name,
                "scientific_name": d.scientific_name,
                "species_code": d.species_code,
                "detected_at": d.detected_at.isoformat(),
            }
            self._trigger_event(event.event_type, data)
            self.async_write_ha_state()
            self.hass.bus.async_fire(
                f"{DOMAIN}_bird",
                {
                    "entity_id": self.entity_id,
                    "device_id": self.device_entry.id if self.device_entry else None,
                    "type": event.event_type,
                    **data,
                },
            )
        super()._handle_coordinator_update()
