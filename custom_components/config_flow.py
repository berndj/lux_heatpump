"""UI configuration for the Luxtronik-v1 controller."""

import logging
import socket
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.helpers import config_validation as cv
from homeassistant.util import slugify

from .const import CONF_LEGACY_NAMES, DEFAULT_PORT, DOMAIN
from .controller import endpoint_id

_LOGGER = logging.getLogger(__name__)


def _validate_connection(host: str, port: int) -> None:
    """Check the IPv4 TCP endpoint used by the heatpump engine."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect((host, port))


class LuxHeatpumpConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure a Luxtronik controller with its own connection and name."""

    VERSION = 1

    def _name_in_use(self, name: str) -> bool:
        """Avoid namespace collisions with entries and concurrent setup flows."""
        namespace = slugify(name)
        return any(
            slugify(entry.data.get(CONF_NAME, entry.data[CONF_HOST])) == namespace
            for entry in self._async_current_entries()
        ) or any(
            slugify(
                flow["context"].get("title_placeholders", {}).get(CONF_NAME, "")
            ) == namespace
            for flow in self._async_in_progress()
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Configure the controller's IP address or hostname and TCP port."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            name = user_input.get(CONF_NAME, "").strip() or host
            entries = self._async_current_entries()
            if not host:
                errors[CONF_HOST] = "invalid_host"
            elif any(
                endpoint_id(entry.data[CONF_HOST], entry.data[CONF_PORT])
                == endpoint_id(host, port)
                for entry in entries
            ):
                return self.async_abort(reason="already_configured")
            elif not any(character.isalnum() for character in name):
                errors[CONF_NAME] = "invalid_name"
            elif self._name_in_use(name):
                errors[CONF_NAME] = "duplicate_name"
            else:
                self.context["title_placeholders"] = {CONF_NAME: name}
                await self.async_set_unique_id(endpoint_id(host, port))
                self._abort_if_unique_id_configured()
                try:
                    await self.hass.async_add_executor_job(
                        _validate_connection, host, port
                    )
                except OSError as err:
                    _LOGGER.warning("Cannot connect to Luxtronik controller: %s", err)
                    errors["base"] = "cannot_connect"
                else:
                    if self._name_in_use(name):
                        errors[CONF_NAME] = "duplicate_name"
                    else:
                        return self.async_create_entry(
                            title=f"{name} ({host}:{port})",
                            data={
                                CONF_HOST: host,
                                CONF_PORT: port,
                                CONF_NAME: name,
                                CONF_LEGACY_NAMES: not self._async_current_entries(),
                            },
                        )

            self.context.pop("title_placeholders", None)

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
                    vol.Optional(
                        CONF_NAME,
                        default=(user_input or {}).get(CONF_NAME, ""),
                    ): cv.string,
                }
            ),
            errors=errors,
        )
