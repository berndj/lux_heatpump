"""Tests for UI configuration and controller lifecycle."""

import asyncio
from pathlib import Path
import shutil
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant import loader
from homeassistant.config_entries import ConfigEntries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
import voluptuous as vol

from lux_heatpump import async_setup_entry, async_unload_entry
from lux_heatpump.config_flow import LuxHeatpumpConfigFlow
from lux_heatpump.const import DOMAIN
from lux_heatpump.heatpump_engine import my_heatpump_engine
from lux_heatpump.sensor import async_setup_entry as async_setup_sensors
from lux_heatpump.sensor import setup_platform


@pytest_asyncio.fixture
async def hass(tmp_path):
    """Provide the real Home Assistant state machine with mocked entry storage."""
    instance = HomeAssistant(str(tmp_path))
    instance.config_entries = MagicMock()
    instance.config_entries.async_entries.return_value = []
    instance.config_entries.async_forward_entry_setups = AsyncMock()
    instance.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    yield instance
    await instance.async_block_till_done()
    await instance.async_stop()


def make_flow(hass):
    flow = LuxHeatpumpConfigFlow()
    flow.hass = hass
    flow.context = {"source": "user"}
    flow.handler = DOMAIN
    return flow


@pytest.mark.asyncio
async def test_form_validates_port(hass):
    result = await make_flow(hass).async_step_user()
    assert result["type"] == FlowResultType.FORM
    schema = result["data_schema"]
    assert schema({CONF_HOST: "127.0.0.1"})[CONF_PORT] == 4322
    for port in (0, 65536, "not-a-port"):
        with pytest.raises(vol.Invalid):
            schema({CONF_HOST: "127.0.0.1", CONF_PORT: port})


@pytest.mark.asyncio
async def test_flow_connects_to_configured_endpoint(hass):
    closed = asyncio.Event()

    async def handle_client(reader, writer):
        writer.close()
        await writer.wait_closed()
        closed.set()

    server = await asyncio.start_server(handle_client, "127.0.0.1", 0)
    try:
        port = server.sockets[0].getsockname()[1]
        result = await make_flow(hass).async_step_user(
            {CONF_HOST: " 127.0.0.1 ", CONF_PORT: port}
        )
        await asyncio.wait_for(closed.wait(), timeout=5)
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"] == {CONF_HOST: "127.0.0.1", CONF_PORT: port}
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
@pytest.mark.parametrize("yaml", [False, True])
async def test_second_controller_is_rejected(hass, yaml):
    if yaml:
        hass.data[DOMAIN] = my_heatpump_engine
    else:
        hass.config_entries.async_entries.return_value = [MagicMock()]
    result = await make_flow(hass).async_step_user()
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"


@pytest.mark.asyncio
async def test_entry_setup_polling_and_unload(hass):
    entry = SimpleNamespace(data={CONF_HOST: "127.0.0.1", CONF_PORT: 4323})
    assert await async_setup_entry(hass, entry)
    hass.config_entries.async_forward_entry_setups.assert_awaited_once_with(
        entry, [Platform.SENSOR]
    )

    entities = []
    await async_setup_sensors(hass, entry, entities.extend)
    assert len(entities) == 6
    assert hass.states.get(f"{DOMAIN}.controller_host").state == "127.0.0.1"
    assert hass.states.get(f"{DOMAIN}.controller_port").state == "4323"
    assert {entity.unique_id for entity in entities} == {
        f"baba-cafe:4322:{index}" for index in range(1, 7)
    }
    with patch.object(my_heatpump_engine, "poll_for_stats") as poll:
        for entity in entities:
            entity.hass = hass
            await hass.async_add_executor_job(entity.update)
        assert poll.call_count == 6
        poll.assert_called_with("127.0.0.1", 4323)

    with patch.object(my_heatpump_engine, "sock") as sock:
        my_heatpump_engine.polls = 10
        assert await async_unload_entry(hass, entry)
        sock.close.assert_called_once()
    assert DOMAIN not in hass.data
    assert not hass.states.async_all(DOMAIN)
    assert my_heatpump_engine.polls == 0
    await async_setup_sensors(hass, entry, entities.extend)
    assert DOMAIN in hass.data


@pytest.mark.asyncio
async def test_failed_unload_keeps_controller(hass):
    hass.data[DOMAIN] = my_heatpump_engine
    hass.config_entries.async_unload_platforms.return_value = False
    with patch.object(my_heatpump_engine, "sock") as sock:
        assert not await async_unload_entry(hass, MagicMock())
        sock.close.assert_not_called()
    assert hass.data[DOMAIN] is my_heatpump_engine


@pytest.mark.asyncio
async def test_yaml_setup_still_uses_legacy_keys(hass):
    entities = []
    await hass.async_add_executor_job(
        setup_platform,
        hass,
        {"ser2net-host": "localhost", "ser2net-port": "4324"},
        entities.extend,
    )
    assert len(entities) == 6
    assert my_heatpump_engine.host == "localhost"
    assert my_heatpump_engine.port == 4324
    assert hass.states.get(f"{DOMAIN}.controller_port").state == "4324"


@pytest.mark.asyncio
async def test_installed_integration_starts_ui_flow(hass, tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[1]
    installed = tmp_path / "custom_components" / DOMAIN
    installed.mkdir(parents=True)
    for name in (
        "__init__.py", "const.py", "heatpump_engine.py", "sensor.py",
        "config_flow.py", "manifest.json", "strings.json",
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
