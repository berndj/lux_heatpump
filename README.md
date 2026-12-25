# Home Assistant Integration for Luxtronik-v1 Heat Pump Sensors

Read-only (for now) Home Assistant custom component that polls a **Luxtronik-v1** heat pump over RS-232 bridged to TCP via `ser2net`.

![Luxtronik-v1 architecture diagram](./docs/luxtronik-architecture.jpeg)

## Prerequisites

- A Luxtronik-v1 controller board connected via RS-232 / USB-UART to a host running `ser2net`.
- Example `ser2net` config (typically `/etc/ser2net.yaml`):

```yaml
define: &banner \r\nser2net port \p device \d [\B] (Debian GNU/Linux)\r\n\r\n

connection: &heatpump_rs232
  accepter: tcp,4322
  enable: on
  options:
    kickolduser: true
  connector: serialdev,/dev/serial/by-id/usb-FTDI_FT232R_USB_UART_B0028CZ9-if00-port0,57600n81,local

  
