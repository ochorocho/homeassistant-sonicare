# Changelog

## 0.1.1

- Read the battery before the optional GATT dump, while the BLE link is freshest.
- Distinguish a genuinely absent Battery Level characteristic from a read that
  failed because the handle dropped the connection after service discovery (the
  old "not available" message was misleading — the characteristic can be present).
- GATT dump now logs the live connection state and warns when the tree is served
  from BlueZ cache after the link dropped.

## 0.1.0

- Initial release.
- BLE presence detection (`binary_sensor`), RSSI and last-seen sensors from
  advertisements.
- Optional battery readout via the standard Bluetooth Battery Service.
- Discovery mode (empty `mac`) that logs nearby BLE devices.
- `debug_gatt_dump` option to log the full GATT tree for reverse-engineering
  model-specific brushing characteristics.
- Publishes state to Home Assistant Core via the Supervisor REST proxy (no MQTT).
