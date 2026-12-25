# Home Assistant integration for Luxtronik-v1 based heatpump sensors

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
        YAML["configuration.yaml: platform lux_heatpump"]
        COMP["custom_components/lux_heatpump/sensor.py"]
    end

    RS232 --> USB --> SER2NET
    SER2NET -- "TCP stream (ser2net-host:ser2net-port)" --> COMP
    YAML -. "loads" .-> COMP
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

1. Copy this integration folder to `<config_dir>/custom_components/lux_heatpump/` (ensure it includes `manifest.json` and `sensor.py`).
2. Add the sensor platform configuration to `<config_dir>/configuration.yaml`:

```yaml
sensor:
  - platform: lux_heatpump
    ser2net-host: <ser2net_host>
    ser2net-port: 4322
```

3. Restart Home Assistant so the custom component is loaded.

## TODO

- [ ] Add configuration workflow for hostname, port
- [ ] Add mode indication (off, party, auto)
- [ ] Add mode configuration (off, party, auto)
