# Philips Sonicare BLE Bridge — Documentation

## How it works

The add-on runs a small Python process (`sonicare_bridge.py`) that, on an
interval, scans for your Sonicare over Bluetooth LE and pushes state to Home
Assistant Core using the Supervisor proxy endpoint
`http://supervisor/core/api/states/<entity_id>`. The `SUPERVISOR_TOKEN` used for
auth is injected because `homeassistant_api: true` is set in the add-on manifest.

Bluetooth access is provided by `host_dbus: true`, which lets `bleak` talk to the
host's BlueZ over D-Bus.

## Important trade-off: REST-API states are not integration-backed

Because an add-on cannot register entities the way a custom integration can, this
bridge *sets states directly* via the REST API. Consequences to be aware of:

- The states are recreated every scan cycle, but they are **cleared when Home
  Assistant Core restarts** — they reappear on the next scan (within
  `scan_interval` seconds).
- There is **no device-registry entry** and no config entry; you cannot rename or
  group them via the device UI. `device_class`, `unit_of_measurement` and
  `friendly_name` are set via state attributes so Lovelace cards and history
  (recorder) still work.

If you later want proper, restart-persistent entities with a device, switch the
publishing layer to **MQTT discovery** (requires the Mosquitto/MQTT add-on). The
scan/BLE logic stays the same; only the `HomeAssistant.set_state` calls change to
MQTT publishes.

## Configuration

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `mac` | string | *(empty)* | Your brush's BLE MAC, e.g. `AA:BB:CC:DD:EE:FF`. Leave empty for discovery mode. |
| `scan_interval` | int (5–3600) | `30` | Seconds between scan cycles. |
| `entity_prefix` | string | `sonicare` | Prefix for the created entity IDs. |
| `connect_for_battery` | bool | `false` | Connect via GATT to read the battery level. Uses more power on the brush. |
| `debug_gatt_dump` | bool | `false` | When connecting, log the full GATT tree (services + characteristics + readable values). |
| `log_level` | list | `info` | `trace`, `debug`, `info`, `notice`, `warning`, `error`, `fatal`. |

## Finding your brush's MAC (discovery mode)

Start the add-on with `mac` empty. Each cycle it logs nearby BLE devices:

```
Nearby BLE devices (set one as 'mac' in the add-on options):
  AA:BB:CC:DD:EE:FF  rssi=-63  name=Philips Sonicare
```

Wake the brush (press its button) so it advertises, copy its address into `mac`,
and restart the add-on.

## Battery and brushing data

- **Battery** is read from the Bluetooth SIG *standard* Battery Service
  (characteristic `0x2A19`). Some Sonicare models expose it, some don't — if it's
  absent you'll see a log line saying so and no battery entity is published.
- **Brushing / session data** (mode, duration, pressure, handle state) lives in
  **vendor-specific GATT characteristics that differ per model** and are not
  published by default, because publishing guessed UUIDs would be wrong. To find
  them, enable `connect_for_battery` **and** `debug_gatt_dump`, brush for a few
  seconds, and read the GATT dump in the log. Once you've identified the relevant
  UUIDs, extend `read_battery()` in `sonicare_bridge.py` (or open an issue with
  your dump and model number).

## Requirements

- A Bluetooth adapter available to the Home Assistant host.
- If you also run the official *Bluetooth* integration or other BLE add-ons, they
  share one adapter; heavy concurrent scanning can cause missed advertisements.
  Increase `scan_interval` if you see flapping presence.
