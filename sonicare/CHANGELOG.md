# Changelog

## 0.1.0

- Initial release.
- BLE presence detection (`binary_sensor`), RSSI and last-seen sensors from
  advertisements.
- Optional battery readout via the standard Bluetooth Battery Service.
- Discovery mode (empty `mac`) that logs nearby BLE devices.
- `debug_gatt_dump` option to log the full GATT tree for reverse-engineering
  model-specific brushing characteristics.
- Publishes state to Home Assistant Core via the Supervisor REST proxy (no MQTT).
