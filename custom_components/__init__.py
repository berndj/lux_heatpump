"""Luxtronik v1 heatpump sensor integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv

from .const import CONF_LEGACY_NAMES, CONTROLLER_STATES, DOMAIN
from .controller import HeatPumpController

PLATFORMS = [Platform.SENSOR]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass, config):
    """Integration setup."""

    # Return boolean to indicate that initialization was successful.
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up sensors from a UI configuration entry."""
    controllers: dict[str, HeatPumpController] = hass.data.setdefault(DOMAIN, {})
    data = dict(entry.data)
    if CONF_LEGACY_NAMES not in data or CONF_NAME not in data:
        # Entries created before multi-instance support own the legacy names.
        data.setdefault(CONF_LEGACY_NAMES, True)
        data.setdefault(CONF_NAME, data[CONF_HOST])
    if data[CONF_LEGACY_NAMES] and any(
        controller.legacy_names for controller in controllers.values()
    ):
        data[CONF_LEGACY_NAMES] = False
    if data != entry.data:
        hass.config_entries.async_update_entry(entry, data=data)

    controllers[entry.entry_id] = HeatPumpController(
        data[CONF_HOST],
        data[CONF_PORT],
        data[CONF_NAME],
        data[CONF_LEGACY_NAMES],
        entry.entry_id,
    )
    setup_complete = False
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        setup_complete = True
    finally:
        if not setup_complete:
            await _async_remove_controller(hass, entry.entry_id)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload sensors and release the controller connection."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    await _async_remove_controller(hass, entry.entry_id)
    return True


async def _async_remove_controller(hass: HomeAssistant, instance_id: str) -> None:
    """Release only the requested controller and its status states."""
    controllers: dict[str, HeatPumpController] = hass.data[DOMAIN]
    controller = controllers[instance_id]
    await hass.async_add_executor_job(controller.close)
    del controllers[instance_id]
    for name in (*CONTROLLER_STATES, "controller_host", "controller_port"):
        hass.states.async_remove(controller.state_id(name))
    if not controllers:
        hass.data.pop(DOMAIN)
