"""Luxtronik v1 heatpump sensor integration."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONTROLLER_STATES, DOMAIN
from .heatpump_engine import my_heatpump_engine

PLATFORMS = [Platform.SENSOR]


async def async_setup(hass, config):
    """Integration setup."""

    # Return boolean to indicate that initialization was successful.
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up sensors from a UI configuration entry."""
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload sensors and release the controller connection."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False

    await hass.async_add_executor_job(my_heatpump_engine.sock.close)
    my_heatpump_engine.polls = 0
    hass.data.pop(DOMAIN, None)
    for name in (*CONTROLLER_STATES, "controller_host", "controller_port"):
        hass.states.async_remove(f"{DOMAIN}.{name}")
    return True
