"""Platform for sensor integration."""

from __future__ import annotations
from datetime import datetime

from homeassistant.config_entries import ConfigEntry
from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONTROLLER_STATES, DOMAIN, HeatPumpType
from .controller import HeatPumpController
from .heatpump_engine import HeatPumpMode, HeatPumpGenStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform from a configuration entry."""
    controller: HeatPumpController = hass.data[DOMAIN][entry.entry_id]
    for name in CONTROLLER_STATES:
        hass.states.async_set(controller.state_id(name), "-")
    hass.states.async_set(controller.state_id("controller_host"), controller.host)
    hass.states.async_set(controller.state_id("controller_port"), controller.port)
    async_add_entities(
        [
            HeatpumpSensor1(controller),
            HeatpumpSensor2(controller),
            HeatpumpSensor3(controller),
            HeatpumpSensor4(controller),
            HeatpumpSensor5(controller),
            HeatpumpSensor6(controller),
        ]
    )


class HeatpumpSensor(SensorEntity):
    """Bind a sensor to its controller without changing legacy entity names."""

    def __init__(self, controller: HeatPumpController) -> None:
        """Initialize this sensor's connection and identity."""
        self.controller = controller
        self.eng = controller.engine
        unique_id = self._attr_unique_id
        if unique_id is None:
            raise ValueError("A heat pump sensor must define a unique ID")
        self._attr_unique_id = controller.sensor_unique_id(unique_id.rsplit(":", 1)[1])
        if not controller.legacy_names:
            self._attr_name = f"{self._attr_name} ({controller.name})"


class HeatpumpSensor1(HeatpumpSensor):
    """Representation of a Sensor."""

    _attr_name = "luxtronik1 Outdoor temperature"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_unique_id = "baba-cafe:4322:1"

    def __init__(self, controller: HeatPumpController) -> None:
        """Init sensor."""
        super().__init__(controller)
        self.heat_mode_cache = HeatPumpMode.UNKNOWN
        self.hot_water_mode_cache = HeatPumpMode.UNKNOWN
        self.main_wp_type_cache = HeatPumpType.UNKNOWN
        self.main_sw_status_cache = "-"
        self.main_biv_level_cache = -1
        self.main_status_cache = HeatPumpGenStatus.UNKNOWN
        self.main_sys_uptime_cache = datetime.fromisoformat("2000-01-01T00:05:23")
        self.main_compact_cache = -1
        self.main_comfort_cache = -1
        self.controller_mac_addr_cache = "-"

    def update(self) -> None:
        """Fetch new state data for the sensor.

        This is the only method that should fetch new data for Home Assistant.
        """
        self.controller.poll_for_stats()
        self._attr_native_value = self.eng.outdoor_temp

        if self.heat_mode_cache != self.eng.heat_circ_mode:
            self.hass.states.set(
                self.controller.state_id("heat_circuit_mode"), self.eng.heat_circ_mode.name
            )
            self.heat_mode_cache = self.eng.heat_circ_mode

        if self.hot_water_mode_cache != self.eng.hot_water_mode:
            self.hass.states.set(
                self.controller.state_id("hot_water_mode"), self.eng.hot_water_mode.name
            )
            self.hot_water_mode_cache = self.eng.hot_water_mode

        if self.main_wp_type_cache != self.eng.main_wp_type:
            self.hass.states.set(
                self.controller.state_id("heat_pump_type"), self.eng.main_wp_type.name
            )
            self.main_wp_type_cache = self.eng.main_wp_type

        if self.main_sw_status_cache != self.eng.main_sw_status:
            self.hass.states.set(
                self.controller.state_id("software_version"), self.eng.main_sw_status
            )
            self.main_sw_status_cache = self.eng.main_sw_status

        if self.main_biv_level_cache != self.eng.main_biv_level:
            self.hass.states.set(
                self.controller.state_id("biv_level"), self.eng.main_biv_level
            )
            self.main_biv_level_cache = self.eng.main_biv_level

        if self.main_status_cache != self.eng.main_status:
            self.hass.states.set(
                self.controller.state_id("operational_status"), self.eng.main_status.name
            )
            self.main_status_cache = self.eng.main_status

        if self.main_sys_uptime_cache != self.eng.main_sys_uptime:
            self.hass.states.set(
                self.controller.state_id("system_uptime"), self.eng.main_sys_uptime
            )
            self.main_sys_uptime_cache = self.eng.main_sys_uptime

        if self.main_compact_cache != self.eng.main_compact:
            self.hass.states.set(self.controller.state_id("compact"), self.eng.main_compact)
            self.main_compact_cache = self.eng.main_compact

        if self.main_comfort_cache != self.eng.main_comfort:
            self.hass.states.set(self.controller.state_id("comfort"), self.eng.main_comfort)
            self.main_comfort_cache = self.eng.main_comfort

        if self.controller_mac_addr_cache != self.eng.mac_id:
            self.hass.states.set(self.controller.state_id("controller_mac"), self.eng.mac_id)
            self.controller_mac_addr_cache = self.eng.mac_id


class HeatpumpSensor2(HeatpumpSensor):
    """Representation of a Sensor."""

    _attr_name = "luxtronik1 heating circuit flow temperature"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_unique_id = "baba-cafe:4322:2"

    def update(self) -> None:
        """Fetch new state data for the sensor.

        This is the only method that should fetch new data for Home Assistant .
        """
        self.controller.poll_for_stats()
        self._attr_native_value = self.eng.heating_circuit_flow_temp


class HeatpumpSensor3(HeatpumpSensor):
    """Representation of a Sensor."""

    _attr_name = "luxtronik1 heating circuit return flow temperature (actual)"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_unique_id = "baba-cafe:4322:3"

    def update(self) -> None:
        """Fetch new state data for the sensor.

        This is the only method that should fetch new data for Home Assistant.
        """
        self.controller.poll_for_stats()
        self._attr_native_value = self.eng.heating_circuit_return_flow_temp_actual


class HeatpumpSensor4(HeatpumpSensor):
    """Representation of a Sensor."""

    _attr_name = "luxtronik1 heating circuit return flow temperature (setpoint)"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_unique_id = "baba-cafe:4322:4"

    def update(self) -> None:
        """Fetch new state data for the sensor.

        This is the only method that should fetch new data for Home Assistant.
        """
        self.controller.poll_for_stats()
        self._attr_native_value = self.eng.heating_circuit_return_flow_temp_setpoint


class HeatpumpSensor5(HeatpumpSensor):
    """Representation of a Sensor."""

    _attr_name = "luxtronik1 hot water temperature (actual)"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_unique_id = "baba-cafe:4322:5"

    def update(self) -> None:
        """Fetch new state data for the sensor.

        This is the only method that should fetch new data for Home Assistant.
        """
        self.controller.poll_for_stats()
        self._attr_native_value = self.eng.domestic_hot_water_temp_actual


class HeatpumpSensor6(HeatpumpSensor):
    """Representation of a Sensor."""

    _attr_name = "luxtronik1 hot water temperature (setpoint)"
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_unique_id = "baba-cafe:4322:6"

    def update(self) -> None:
        """Fetch new state data for the sensor.

        This is the only method that should fetch new data for Home Assistant.
        """
        self.controller.poll_for_stats()
        self._attr_native_value = self.eng.domestic_hot_water_temp_setpoint
