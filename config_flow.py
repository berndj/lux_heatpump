"""UI configuration for the Luxtronik-v1 controller."""

import logging
import socket
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers import config_validation as cv

from .const import DEFAULT_PORT, DOMAIN

_LOGGER = logging.getLogger(__name__)


def _validate_connection(host: str, port: int) -> None:
    """Check the IPv4 TCP endpoint used by the heatpump engine."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect((host, port))


class LuxHeatpumpConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure the single shared Luxtronik controller."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure the controller's IP address or hostname and TCP port."""
        if self._async_current_entries() or DOMAIN in self.hass.data:
            return self.async_abort(reason="single_instance_allowed")

        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            if not host:
                errors[CONF_HOST] = "invalid_host"
            else:
                try:
                    await self.hass.async_add_executor_job(
                        _validate_connection, host, port
                    )
                except OSError as err:
                    _LOGGER.warning("Cannot connect to Luxtronik controller: %s", err)
                    errors["base"] = "cannot_connect"
                else:
                    return self.async_create_entry(
                        title=f"Luxtronik ({host}:{port})",
                        data={CONF_HOST: host, CONF_PORT: port},
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_HOST,
                        default=(user_input or {}).get(CONF_HOST, vol.UNDEFINED),
                    ): cv.string,
                    vol.Required(
                        CONF_PORT,
                        default=(user_input or {}).get(CONF_PORT, DEFAULT_PORT),
                    ): cv.port,
                }
            ),
            errors=errors,
        )
