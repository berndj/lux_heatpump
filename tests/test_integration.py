"""Tests for UI configuration and controller lifecycle."""

import asyncio
from pathlib import Path
import shutil
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT, Platform
from homeassistant import loader
from homeassistant.config_entries import ConfigEntries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import voluptuous as vol

from lux_heatpump import async_setup_entry, async_unload_entry
from lux_heatpump.config_flow import LuxHeatpumpConfigFlow
from lux_heatpump.const import CONF_LEGACY_NAMES, DOMAIN
from lux_heatpump.heatpump_engine import HeatPumpMode
from lux_heatpump.sensor import async_setup_entry as async_setup_sensors


@pytest_asyncio.fixture
async def hass(tmp_path):
    """Provide the real Home Assistant state machine with mocked entry storage."""
    instance = HomeAssistant(str(tmp_path))
    instance.config_entries = MagicMock()
    instance.config_entries.async_entries.return_value = []
    instance.config_entries.async_entry_for_domain_unique_id.return_value = None
    instance.config_entries.flow.async_progress_by_handler.return_value = []
    instance.config_entries.async_forward_entry_setups = AsyncMock()
    instance.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    yield instance
    await instance.async_block_till_done()
    for controller in instance.data.get(DOMAIN, {}).values():
        controller.close()
    await instance.async_stop()


def make_flow(hass):
    flow = LuxHeatpumpConfigFlow()
    flow.hass = hass
    flow.context = {"source": "user"}
    flow.handler = DOMAIN
    return flow


def make_entry(instance_id="first", host="127.0.0.1", port=4323, name=None, legacy=True):
    return SimpleNamespace(
        entry_id=instance_id,
        data={
            CONF_HOST: host,
            CONF_PORT: port,
            CONF_NAME: name or host,
            CONF_LEGACY_NAMES: legacy,
        },
    )


async def setup_sensors(hass, entry):
    assert await async_setup_entry(hass, entry)
    entities = []
    await async_setup_sensors(hass, entry, entities.extend)
    for entity in entities:
        entity.hass = hass
    return entities


@pytest.mark.asyncio
async def test_form_validates_port(hass):
    result = await make_flow(hass).async_step_user()
    assert result["type"] == FlowResultType.FORM
    schema = result["data_schema"]
    assert schema({CONF_HOST: "127.0.0.1"})[CONF_PORT] == 4322
    assert schema({CONF_HOST: "127.0.0.1"})[CONF_NAME] == ""
    for port in (0, 65536, "not-a-port"):
        with pytest.raises(vol.Invalid):
            schema({CONF_HOST: "127.0.0.1", CONF_PORT: port})


@pytest.mark.asyncio
@pytest.mark.parametrize("name", [None, "Main heat pump"])
async def test_flow_connects_to_configured_endpoint(hass, name):
    closed = asyncio.Event()

    async def handle_client(reader, writer):
        writer.close()
        await writer.wait_closed()
        closed.set()

    server = await asyncio.start_server(handle_client, "127.0.0.1", 0)
    try:
        port = server.sockets[0].getsockname()[1]
        user_input = {CONF_HOST: " 127.0.0.1 ", CONF_PORT: port}
        if name:
            user_input[CONF_NAME] = name
        result = await make_flow(hass).async_step_user(user_input)
        await asyncio.wait_for(closed.wait(), timeout=5)
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"] == {
            CONF_HOST: "127.0.0.1",
            CONF_PORT: port,
            CONF_NAME: name or "127.0.0.1",
            CONF_LEGACY_NAMES: True,
        }
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [ConnectionRefusedError("refused"), TimeoutError()])
async def test_connection_error_keeps_form(hass, error):
    with patch("lux_heatpump.config_flow._validate_connection", side_effect=error):
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: "127.0.0.1", CONF_PORT: 4323}
        )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert result["data_schema"]({CONF_HOST: "127.0.0.1"})[CONF_PORT] == 4323


@pytest.mark.asyncio
async def test_blank_host_does_not_connect(hass):
    with patch("lux_heatpump.config_flow._validate_connection") as connect:
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: "  ", CONF_PORT: 4322}
        )
    assert result["errors"] == {CONF_HOST: "invalid_host"}
    connect.assert_not_called()


@pytest.mark.asyncio
async def test_second_controller_uses_hostname_by_default(hass):
    hass.config_entries.async_entries.return_value = [make_entry()]
    with patch("lux_heatpump.config_flow._validate_connection"):
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: "garage.local", CONF_PORT: 4322}
        )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_NAME] == "garage.local"
    assert result["data"][CONF_LEGACY_NAMES] is False


@pytest.mark.asyncio
async def test_duplicate_endpoint_is_rejected_before_connecting(hass):
    hass.config_entries.async_entries.return_value = [
        make_entry(host="Bridge.local.", port=4322)
    ]
    with patch("lux_heatpump.config_flow._validate_connection") as connect:
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: "bridge.local", CONF_PORT: 4322, CONF_NAME: "Other"}
        )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    connect.assert_not_called()


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["", "Garage!", "!!!"])
async def test_names_must_have_unique_state_namespaces(hass, name):
    hass.config_entries.async_entries.return_value = [
        make_entry(host="garage.local", port=4322, name="Garage")
    ]
    with patch("lux_heatpump.config_flow._validate_connection") as connect:
        result = await make_flow(hass).async_step_user(
            {
                CONF_HOST: "garage.local",
                CONF_PORT: 4323,
                CONF_NAME: name or "Garage",
            }
        )
    assert result["errors"] == {
        CONF_NAME: "invalid_name" if name == "!!!" else "duplicate_name"
    }
    connect.assert_not_called()


@pytest.mark.asyncio
async def test_same_bridge_on_different_port_with_unique_name(hass):
    hass.config_entries.async_entries.return_value = [
        make_entry(host="bridge.local", port=4322)
    ]
    with patch("lux_heatpump.config_flow._validate_connection"):
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: "bridge.local", CONF_PORT: 4323, CONF_NAME: "Garage"}
        )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_NAME] == "Garage"
    assert result["data"][CONF_LEGACY_NAMES] is False


@pytest.mark.asyncio
async def test_concurrent_setup_cannot_claim_same_name(hass):
    hass.config_entries.flow.async_progress_by_handler.return_value = [
        {
            "flow_id": "other-flow",
            "context": {"title_placeholders": {CONF_NAME: "Garage"}},
        }
    ]
    with patch("lux_heatpump.config_flow._validate_connection") as connect:
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: "bridge.local", CONF_PORT: 4323, CONF_NAME: "Garage!"}
        )
    assert result["errors"] == {CONF_NAME: "duplicate_name"}
    connect.assert_not_called()


@pytest.mark.asyncio
async def test_entry_setup_polling_and_unload(hass):
    entry = make_entry(name="Main heat pump")
    entities = await setup_sensors(hass, entry)
    hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
        entry, [Platform.SENSOR]
    )

    assert len(entities) == 6
    assert [entity.name for entity in entities] == [
        "luxtronik1 Outdoor temperature",
        "luxtronik1 heating circuit flow temperature",
        "luxtronik1 heating circuit return flow temperature (actual)",
        "luxtronik1 heating circuit return flow temperature (setpoint)",
        "luxtronik1 hot water temperature (actual)",
        "luxtronik1 hot water temperature (setpoint)",
    ]
    assert hass.states.get(f"{DOMAIN}.controller_host").state == "127.0.0.1"
    assert hass.states.get(f"{DOMAIN}.controller_port").state == "4323"
    assert {entity.unique_id for entity in entities} == {
        f"baba-cafe:4322:{index}" for index in range(1, 7)
    }
    engine = hass.data[DOMAIN][entry.entry_id].engine
    with patch.object(engine, "poll_for_stats") as poll:
        for entity in entities:
            await hass.async_add_executor_job(entity.update)
        assert poll.call_count == 6
        poll.assert_called_with("127.0.0.1", 4323)

    assert await async_unload_entry(hass, entry)
    assert engine.sock.fileno() == -1
    assert DOMAIN not in hass.data
    assert not hass.states.async_all(DOMAIN)
    await setup_sensors(hass, entry)
    assert DOMAIN in hass.data


@pytest.mark.asyncio
async def test_failed_unload_keeps_controller(hass):
    entry = make_entry()
    await setup_sensors(hass, entry)
    controller = hass.data[DOMAIN][entry.entry_id]
    hass.config_entries.async_unload_platforms.return_value = False
    with patch.object(controller.engine, "sock") as sock:
        assert not await async_unload_entry(hass, entry)
        sock.close.assert_not_called()
    assert hass.data[DOMAIN][entry.entry_id] is controller


@pytest.mark.asyncio
async def test_controllers_poll_and_publish_independently(hass):
    first = make_entry(name="Main")
    second = make_entry(
        "second", host="garage.local", port=4322, name="Garage", legacy=False
    )
    first_entities = await setup_sensors(hass, first)
    second_entities = await setup_sensors(hass, second)
    first_engine = hass.data[DOMAIN]["first"].engine
    second_engine = hass.data[DOMAIN]["second"].engine
    assert first_engine is not second_engine
    assert first_engine.sock is not second_engine.sock
    assert second_entities[0].name == "luxtronik1 Outdoor temperature (Garage)"
    assert set(entity.unique_id for entity in first_entities).isdisjoint(
        entity.unique_id for entity in second_entities
    )

    first_engine.outdoor_temp = 7.5
    first_engine.heat_circ_mode = HeatPumpMode.AUTO
    second_engine.outdoor_temp = -3.0
    second_engine.heat_circ_mode = HeatPumpMode.OFF
    with (
        patch.object(first_engine, "poll_for_stats") as first_poll,
        patch.object(second_engine, "poll_for_stats") as second_poll,
    ):
        await asyncio.gather(
            *(hass.async_add_executor_job(entity.update) for entity in first_entities),
            *(hass.async_add_executor_job(entity.update) for entity in second_entities),
        )
    first_poll.assert_called_with("127.0.0.1", 4323)
    second_poll.assert_called_with("garage.local", 4322)
    assert first_entities[0].native_value == 7.5
    assert second_entities[0].native_value == -3.0
    assert hass.states.get(f"{DOMAIN}.heat_circuit_mode").state == "AUTO"
    assert hass.states.get(f"{DOMAIN}.heat_circuit_mode_garage").state == "OFF"
    assert hass.states.get(f"{DOMAIN}.controller_host").state == "127.0.0.1"
    assert hass.states.get(f"{DOMAIN}.controller_host_garage").state == "garage.local"

    assert await async_unload_entry(hass, second)
    assert second_engine.sock.fileno() == -1
    assert first_engine.sock.fileno() != -1
    assert hass.states.get(f"{DOMAIN}.heat_circuit_mode").state == "AUTO"
    assert hass.states.get(f"{DOMAIN}.heat_circuit_mode_garage") is None
    assert set(hass.data[DOMAIN]) == {"first"}


@pytest.mark.asyncio
async def test_secondary_keeps_its_names_when_primary_is_removed(hass):
    first = make_entry()
    second = make_entry("second", name="Garage", legacy=False)
    await setup_sensors(hass, first)
    entities = await setup_sensors(hass, second)
    identities = [(entity.name, entity.unique_id) for entity in entities]
    assert await async_unload_entry(hass, first)
    assert await async_unload_entry(hass, second)
    assert DOMAIN not in hass.data
    reloaded = await setup_sensors(hass, second)
    assert [(entity.name, entity.unique_id) for entity in reloaded] == identities
    assert hass.states.get(f"{DOMAIN}.controller_host") is None
    assert hass.states.get(f"{DOMAIN}.controller_host_garage") is not None


@pytest.mark.asyncio
async def test_concurrent_first_entries_cannot_share_legacy_names(hass):
    await setup_sensors(hass, make_entry())
    second = make_entry("second", name="Garage")
    entities = await setup_sensors(hass, second)
    assert entities[0].name == "luxtronik1 Outdoor temperature (Garage)"
    assert entities[0].unique_id == f"{DOMAIN}:second:1"
    updated_data = dict(second.data)
    updated_data[CONF_LEGACY_NAMES] = False
    hass.config_entries.async_update_entry.assert_called_once_with(
        second, data=updated_data
    )


@pytest.mark.asyncio
async def test_existing_single_entry_is_migrated_without_renaming(hass):
    entry = SimpleNamespace(
        entry_id="existing",
        data={CONF_HOST: "bridge.local", CONF_PORT: 4322},
    )
    entities = await setup_sensors(hass, entry)
    hass.config_entries.async_update_entry.assert_called_once_with(
        entry,
        data={
            CONF_HOST: "bridge.local",
            CONF_PORT: 4322,
            CONF_NAME: "bridge.local",
            CONF_LEGACY_NAMES: True,
        },
    )
    assert entities[0].name == "luxtronik1 Outdoor temperature"
    assert entities[0].unique_id == "baba-cafe:4322:1"
    assert hass.states.get(f"{DOMAIN}.controller_host").state == "bridge.local"


@pytest.mark.asyncio
async def test_setup_failure_closes_only_failed_controller(hass):
    first = make_entry()
    await setup_sensors(hass, first)
    first_engine = hass.data[DOMAIN]["first"].engine
    second = make_entry("second", name="Garage", legacy=False)
    hass.config_entries.async_forward_entry_setups.side_effect = RuntimeError("failed")
    with pytest.raises(RuntimeError, match="failed"):
        await async_setup_entry(hass, second)
    assert set(hass.data[DOMAIN]) == {"first"}
    assert first_engine.sock.fileno() != -1
    assert hass.states.get(f"{DOMAIN}.controller_host").state == "127.0.0.1"


@pytest.mark.asyncio
async def test_installed_integration_starts_ui_flow(hass, tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1]
    installed = tmp_path / "custom_components" / DOMAIN
    installed.mkdir(parents=True)
    for name in (
        "__init__.py", "const.py", "heatpump_engine.py", "sensor.py",
        "config_flow.py", "controller.py", "manifest.json", "strings.json",
    ):
        shutil.copyfile(source / name, installed / name)
    shutil.copytree(source / "translations", installed / "translations")
    monkeypatch.syspath_prepend(str(tmp_path))
    loader.async_setup(hass)
    hass.config_entries = ConfigEntries(hass, {})
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "user"
    hass.config_entries.flow.async_abort(result["flow_id"])
