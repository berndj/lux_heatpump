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
        YAML["configuration.yaml: platform lux_heatpump"]
        COMP["custom_components/lux_heatpump/sensor.py"]
    end

    RS232 --> USB --> SER2NET
    SER2NET -- "TCP stream (ser2net-host:4322)" --> COMP
    YAML -. "loads" .-> COMP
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
4. Enter the IPv4 address or hostname of the `ser2net` bridge and its TCP port (default: **4322**).
5. Submit the form. The integration checks the TCP connection and adds the sensors without another restart.

Only one controller is supported. If migrating from YAML, remove the existing
`lux_heatpump` sensor configuration and restart before adding it through the UI.
To remove a UI-configured controller, delete its integration entry; this unloads
the sensors and closes the connection. To change its address or port, delete and
add the entry again.

### Legacy YAML configuration

YAML configuration remains supported as an alternative to UI setup:

```yaml
sensor:
  - platform: lux_heatpump
    ser2net-host: <ser2net_host>
    ser2net-port: 4322
```

Restart Home Assistant after changing YAML configuration. Do not configure the
same integration through both YAML and the UI.

## TODO

- [ ] Add mode indication (off, party, auto)
- [ ] Add mode configuration (off, party, auto)
