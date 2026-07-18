# Home Assistant Sonicare Add-ons

A Home Assistant add-on repository for integrating Philips **Sonicare**
toothbrushes over Bluetooth LE.

## Add-ons

- **[Philips Sonicare BLE Bridge](sonicare/)** — scans your brush over BLE and
  publishes presence, RSSI and battery to Home Assistant via the Core REST API.

## Installation

1. In Home Assistant go to **Settings → Add-ons → Add-on Store**.
2. Open the **⋮** menu (top right) → **Repositories**.
3. Add this repository's URL:
   `https://github.com/jochenroth/homeassistant-sonicare`
4. The **Philips Sonicare BLE Bridge** add-on now appears in the store — install
   it, then follow [its documentation](sonicare/DOCS.md).

## Why an add-on and not an integration?

This is a Supervisor-managed add-on (a Docker container), not a `custom_component`
integration. Add-ons cannot register HA entities directly, so the bridge writes
state to Home Assistant Core through the Supervisor REST proxy. See the add-on's
[DOCS.md](sonicare/DOCS.md) for the trade-offs that implies and the MQTT
alternative.

## Requirements

- Home Assistant OS or Supervised (add-ons require the Supervisor).
- A Bluetooth adapter available to the host.
