# Philips Sonicare BLE Bridge

Home Assistant add-on that connects to a Philips Sonicare toothbrush over
Bluetooth LE and publishes its state to Home Assistant.

## What it does

Each scan cycle the add-on looks for your brush's BLE advertisement and pushes:

| Entity | Source |
| --- | --- |
| `binary_sensor.sonicare_presence` | Advertisement seen this cycle (on/off) |
| `sensor.sonicare_rssi` | Advertisement signal strength (dBm) |
| `sensor.sonicare_last_seen` | Timestamp of the last advertisement |
| `sensor.sonicare_battery` | Battery %, only when `connect_for_battery` is enabled |

Entities are written straight to Home Assistant Core through the Supervisor REST
proxy — no MQTT broker required. Read [DOCS.md](DOCS.md) for the important
trade-off this implies, configuration options, and how to discover your brush's
MAC address and model-specific characteristics.

## Quick start

1. Add this repository to your add-on store (see the repo root README).
2. Install **Philips Sonicare BLE Bridge**.
3. Start it once with `mac` empty and open the log to find your brush's MAC.
4. Put that MAC into the `mac` option, restart, and the entities appear under
   *Developer Tools → States*.
