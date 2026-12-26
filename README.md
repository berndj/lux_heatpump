# Home Assistant integration for Luxtronik-v1 based heat pump controllers

![Lux heatpump logo](brand/icon.png)

Home Assistant custom integration for reading sensors from a Luxtronik-v1 heat pump controller exposed over TCP via `ser2net`.


## Architecture

```mermaid
flowchart LR
    subgraph HeatPump["Luxtronik-v1 Heat Pump"]
        RS232["RS-232 Serial Port (57600n81)"]
    end

    subgraph SerialBridge["Serial-to-TCP Host (Debian)"]
        USB["/dev/serial/by-id/usb-FTDI_..."]
        SER2NET["ser2net TCP :4322"]
    end

    subgraph HA["Home Assistant"]
        UI["Settings: Add integration"]
        COMP["custom_components/lux_heatpump/sensor.py"]
    end

    RS232 --> USB --> SER2NET
    SER2NET -- "TCP stream (ser2net-host:4322)" --> COMP
    UI -. "loads" .-> COMP
```


## Prerequisites

The Luxtronik-v1 controller's RS-232 interface is bridged to TCP using `ser2net`.

Example `ser2net` configuration, normally located at `/etc/ser2net.yaml`:

```yaml
define: &banner \r\nser2net port \p device \d [\B] (Debian GNU/Linux)\r\n\r\n
connection: &heatpump_rs232
    accepter: tcp,4322
    enable: true
    options:
        kickolduser: true
    connector: serialdev,
               /dev/serial/by-id/usb-FTDI_FT232R_USB_UART_B0028CZ9-if00-port0,
               57600n81,local
```

## Installation

1. Copy this integration folder, including `config_flow.py` and `translations/`, to `<config_dir>/custom_components/lux_heatpump/`.
2. Restart Home Assistant once so it discovers the custom integration.
3. Open **Settings > Devices & services > Add integration** and search for **lux_heatpump**.
4. Enter the IPv4 address or hostname of the `ser2net` bridge, its TCP port (default: **4322**), and optionally a unique controller name. The name defaults to the hostname or IP address.
5. Submit the form. The integration checks the TCP connection and adds the sensors without another restart.

The same setup form is used for the first controller and every additional controller.
To add another controller, use **Add integration > lux_heatpump** again with a
different host/port combination. Controller names must also be unique; for
multiple ports on the same bridge, enter distinct names.

The first controller keeps the existing `luxtronik1` sensor names, entity IDs,
unique IDs, and `lux_heatpump` status-state IDs. Its chosen name labels the
integration entry without renaming its sensors. Additional controllers append
their name to sensor names, for example
`luxtronik1 Outdoor temperature (garage)`. Their status-state IDs use a
normalized name suffix, for example `lux_heatpump.controller_host_garage` and
`lux_heatpump.operational_status_garage`.

Each controller has its own connection and polling state. Names remain stable
across restarts and reloads; deleting the first controller does not rename the
remaining controllers or promote one to the legacy names.

YAML configuration is no longer supported. If migrating from YAML, remove the
existing `lux_heatpump` sensor configuration and restart before adding the first
controller through the UI. Its original sensor names and unique IDs are preserved.
To remove a UI-configured controller, delete its integration entry; this unloads
only its sensors and closes only its connection. To change its address, port, or
name, delete and add the entry again.

## TODO

- [ ] Add mode indication (off, party, auto)
- [ ] Add mode configuration (off, party, auto)
