#!/usr/bin/with-contenv bashio
# ==============================================================================
# Read the add-on options with bashio, export them for the Python bridge, and
# hand over to it. SUPERVISOR_TOKEN is injected by the Supervisor because
# `homeassistant_api: true` is set in config.yaml.
# ==============================================================================
set -e

export SONICARE_MAC="$(bashio::config 'mac')"
export SONICARE_SCAN_INTERVAL="$(bashio::config 'scan_interval')"
export SONICARE_ENTITY_PREFIX="$(bashio::config 'entity_prefix')"
export SONICARE_CONNECT_FOR_BATTERY="$(bashio::config 'connect_for_battery')"
export SONICARE_DEBUG_GATT_DUMP="$(bashio::config 'debug_gatt_dump')"
export SONICARE_LOG_LEVEL="$(bashio::config 'log_level')"

# http://supervisor/core/api is the Supervisor proxy to Home Assistant Core.
export SONICARE_HA_API="http://supervisor/core/api"

if ! bashio::config.has_value 'mac'; then
  bashio::log.warning \
    "No 'mac' configured — the bridge will scan and log nearby BLE devices so " \
    "you can identify your Sonicare, then exit each cycle without publishing."
fi

bashio::log.info "Starting Philips Sonicare BLE Bridge..."
exec python3 /sonicare_bridge.py
