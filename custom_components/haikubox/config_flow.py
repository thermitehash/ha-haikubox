"""Set up a Haikubox from its serial or share link."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)
import voluptuous as vol

from .api import HaikuboxClient, HaikuboxError, HaikuboxNotFound, parse_serial
from .const import (
    CONF_SCAN_INTERVAL,
    CONF_SERIAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .coordinator import HaikuboxConfigEntry


class HaikuboxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Ask for the serial, check it with Haikubox, and add the box."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the serial or share link."""
        errors: dict[str, str] = {}
        if user_input is not None:
            serial = parse_serial(user_input[CONF_SERIAL])
            if serial is None:
                errors[CONF_SERIAL] = "invalid_serial"
            else:
                await self.async_set_unique_id(serial.lower())
                self._abort_if_unique_id_configured()
                client = HaikuboxClient(async_get_clientsession(self.hass), serial)
                try:
                    info = await client.info()
                except HaikuboxNotFound:
                    errors[CONF_SERIAL] = "not_found"
                except HaikuboxError:
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=info.name, data={CONF_SERIAL: serial}
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_SERIAL): TextSelector()}),
            errors=errors,
            description_placeholders={
                "link_example": "https://birds.haikubox.com/listen/<serial>"
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(entry: HaikuboxConfigEntry) -> HaikuboxOptionsFlow:
        """Return the polling options flow."""
        return HaikuboxOptionsFlow()


class HaikuboxOptionsFlow(OptionsFlowWithReload):
    """How often to check for new birds."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask how often to poll."""
        if user_input is not None:
            return self.async_create_entry(
                data={CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL])}
            )
        current = self.config_entry.options.get(
            CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SCAN_INTERVAL, default=current): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            max=MAX_SCAN_INTERVAL,
                            step=1,
                            unit_of_measurement="min",
                            mode=NumberSelectorMode.BOX,
                        )
                    )
                }
            ),
        )
