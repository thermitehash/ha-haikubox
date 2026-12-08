"""Base entity for a Haikubox."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HaikuboxCoordinator


class HaikuboxEntity(CoordinatorEntity[HaikuboxCoordinator]):
    """Shares the Haikubox device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HaikuboxCoordinator, key: str) -> None:
        """Attach the entity to the box's device."""
        super().__init__(coordinator)
        serial = coordinator.info.serial.lower()
        self._attr_unique_id = f"{serial}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
            name=coordinator.info.name,
            manufacturer="Haikubox",
            model="Haikubox",
            configuration_url=f"https://birds.haikubox.com/listen/{coordinator.info.serial}",
        )
