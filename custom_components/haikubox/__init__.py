"""The Haikubox integration: bird detections from a Haikubox."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .api import HaikuboxClient, HaikuboxError
from .const import CONF_SERIAL, DOMAIN, STORAGE_VERSION
from .coordinator import HaikuboxConfigEntry, HaikuboxCoordinator

PLATFORMS = [Platform.EVENT, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: HaikuboxConfigEntry) -> bool:
    """Connect to the box and start polling."""
    client = HaikuboxClient(async_get_clientsession(hass), entry.data[CONF_SERIAL])
    try:
        info = await client.info()
    except HaikuboxError as err:
        raise ConfigEntryNotReady(f"Couldn't reach Haikubox: {err}") from err
    coordinator = HaikuboxCoordinator(hass, entry, client, info)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HaikuboxConfigEntry) -> bool:
    """Stop polling and save what we know."""
    await entry.runtime_data.async_flush()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: HaikuboxConfigEntry) -> None:
    """Delete the saved species list when the box is removed."""
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
