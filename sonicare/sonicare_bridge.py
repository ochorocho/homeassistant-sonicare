"""Philips Sonicare BLE → Home Assistant Core bridge.

Runs as a Home Assistant add-on. Each cycle it scans for the configured Sonicare
toothbrush over Bluetooth LE and pushes state to Home Assistant Core through the
Supervisor REST proxy (``http://supervisor/core/api/states/<entity_id>``).

Published entities (``<prefix>`` defaults to ``sonicare``):
  * ``binary_sensor.<prefix>_presence`` — on/off from BLE advertisements
  * ``sensor.<prefix>_rssi``            — advertisement signal strength (dBm)
  * ``sensor.<prefix>_last_seen``       — ISO timestamp of the last advertisement
  * ``sensor.<prefix>_battery``         — %, only when ``connect_for_battery`` is on

NOTE: states pushed via the REST API are not backed by an integration. They are
recreated every cycle but are cleared when Home Assistant Core restarts (until
the next scan re-pushes them) and get no device-registry entry. See DOCS.md.
"""

from __future__ import annotations

import asyncio
import logging
import os
import signal
from datetime import datetime, timezone

import aiohttp
from bleak import BleakClient, BleakScanner
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData
from bleak_retry_connector import establish_connection

# Bluetooth SIG standard Battery Service / Battery Level. These are part of the
# GATT spec (not Sonicare-specific guesses); many devices expose them.
BATTERY_LEVEL_UUID = "00002a19-0000-1000-8000-00805f9b34fb"

_LOG_LEVELS = {
    "trace": logging.DEBUG,
    "debug": logging.DEBUG,
    "info": logging.INFO,
    "notice": logging.INFO,
    "warning": logging.WARNING,
    "error": logging.ERROR,
    "fatal": logging.CRITICAL,
}

_LOGGER = logging.getLogger("sonicare")


class Config:
    """Add-on options, read from the environment set by run.sh."""

    def __init__(self) -> None:
        self.mac = (os.environ.get("SONICARE_MAC") or "").strip().upper()
        self.scan_interval = int(os.environ.get("SONICARE_SCAN_INTERVAL", "30"))
        self.entity_prefix = os.environ.get("SONICARE_ENTITY_PREFIX", "sonicare").strip()
        self.connect_for_battery = _as_bool(os.environ.get("SONICARE_CONNECT_FOR_BATTERY"))
        self.debug_gatt_dump = _as_bool(os.environ.get("SONICARE_DEBUG_GATT_DUMP"))
        self.log_level = os.environ.get("SONICARE_LOG_LEVEL", "info").lower()
        self.ha_api = os.environ.get("SONICARE_HA_API", "http://supervisor/core/api")
        self.token = os.environ.get("SUPERVISOR_TOKEN", "")


def _as_bool(value: str | None) -> bool:
    return str(value).strip().lower() in ("true", "1", "yes", "on")


class HomeAssistant:
    """Thin client for pushing states to Home Assistant Core."""

    def __init__(self, config: Config, session: aiohttp.ClientSession) -> None:
        self._base = config.ha_api.rstrip("/")
        self._session = session
        self._headers = {"Authorization": f"Bearer {config.token}"}

    async def set_state(
        self, entity_id: str, state: str, attributes: dict | None = None
    ) -> None:
        url = f"{self._base}/states/{entity_id}"
        payload: dict = {"state": state, "attributes": attributes or {}}
        try:
            async with self._session.post(
                url, json=payload, headers=self._headers, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                if resp.status not in (200, 201):
                    body = await resp.text()
                    _LOGGER.error("Set %s failed (HTTP %s): %s", entity_id, resp.status, body)
                else:
                    _LOGGER.debug("Set %s = %s (HTTP %s)", entity_id, state, resp.status)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            _LOGGER.error("Set %s failed: %s", entity_id, err)


async def dump_gatt(client: BleakClient) -> None:
    """Log the full GATT tree to help identify Sonicare-specific characteristics."""
    _LOGGER.info("---- GATT dump (connected=%s) ----", client.is_connected)
    if not client.is_connected:
        _LOGGER.warning(
            "Link already dropped — the service tree below is from BlueZ cache and "
            "per-characteristic reads will fail. Keep the handle awake (hold its "
            "button / leave it on the charger) so it stays connected long enough."
        )
    for service in client.services:
        _LOGGER.info("Service %s (%s)", service.uuid, service.description)
        for char in service.characteristics:
            value_repr = ""
            if "read" in char.properties:
                try:
                    raw = await client.read_gatt_char(char.uuid)
                    value_repr = f" value={raw.hex()}"
                except Exception as err:  # noqa: BLE001 - best-effort diagnostics
                    value_repr = f" (read failed: {err})"
            _LOGGER.info(
                "  Char %s props=%s%s", char.uuid, ",".join(char.properties), value_repr
            )
    _LOGGER.info("---- end GATT dump ----")


def _has_char(client: BleakClient, uuid: str) -> bool:
    return any(
        char.uuid.lower() == uuid.lower()
        for service in client.services
        for char in service.characteristics
    )


async def read_battery(device: BLEDevice) -> int | None:
    """Connect and read the standard Battery Service level, if available.

    Sonicare handles tend to accept a connection, allow service discovery, then
    drop the link almost immediately, so we read the battery first (while the
    connection is freshest) and only then do the optional GATT dump.
    """
    client = await establish_connection(BleakClient, device, device.address)
    try:
        _LOGGER.info("Connected=%s to %s", client.is_connected, device.address)

        battery: int | None = None
        if not _has_char(client, BATTERY_LEVEL_UUID):
            # Absent characteristic — genuinely unsupported on this model.
            _LOGGER.info("No standard Battery Level characteristic (0x2A19) on this model")
        else:
            try:
                raw = await client.read_gatt_char(BATTERY_LEVEL_UUID)
                battery = int(raw[0])
            except Exception as err:  # noqa: BLE001 - link may have dropped after discovery
                _LOGGER.warning(
                    "Battery characteristic present but read failed "
                    "(handle likely disconnected right after discovery): %s",
                    err,
                )

        if CONFIG.debug_gatt_dump:
            await dump_gatt(client)
        return battery
    finally:
        await client.disconnect()


async def publish_absent(ha: HomeAssistant, prefix: str) -> None:
    await ha.set_state(
        f"binary_sensor.{prefix}_presence",
        "off",
        {"device_class": "connectivity", "friendly_name": "Sonicare presence"},
    )


async def publish_present(
    ha: HomeAssistant,
    prefix: str,
    adv: AdvertisementData,
    battery: int | None,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    await ha.set_state(
        f"binary_sensor.{prefix}_presence",
        "on",
        {"device_class": "connectivity", "friendly_name": "Sonicare presence"},
    )
    await ha.set_state(
        f"sensor.{prefix}_rssi",
        str(adv.rssi),
        {
            "device_class": "signal_strength",
            "unit_of_measurement": "dBm",
            "state_class": "measurement",
            "friendly_name": "Sonicare signal strength",
        },
    )
    await ha.set_state(
        f"sensor.{prefix}_last_seen",
        now,
        {"device_class": "timestamp", "friendly_name": "Sonicare last seen"},
    )
    if battery is not None:
        await ha.set_state(
            f"sensor.{prefix}_battery",
            str(battery),
            {
                "device_class": "battery",
                "unit_of_measurement": "%",
                "state_class": "measurement",
                "friendly_name": "Sonicare battery",
            },
        )


async def scan_once() -> tuple[BLEDevice, AdvertisementData] | None:
    """Return the configured device and its advertisement, or None if not seen."""
    devices = await BleakScanner.discover(
        timeout=min(CONFIG.scan_interval, 15), return_adv=True
    )
    if not CONFIG.mac:
        # Discovery mode: help the user find their Sonicare's MAC.
        _LOGGER.info("Nearby BLE devices (set one as 'mac' in the add-on options):")
        for dev, adv in devices.values():
            _LOGGER.info("  %s  rssi=%s  name=%s", dev.address, adv.rssi, adv.local_name or "?")
        return None
    return devices.get(CONFIG.mac)


async def run_cycle(ha: HomeAssistant) -> None:
    found = await scan_once()
    if found is None:
        if CONFIG.mac:
            _LOGGER.info("Sonicare %s not seen this cycle", CONFIG.mac)
            await publish_absent(ha, CONFIG.entity_prefix)
        return

    device, adv = found
    _LOGGER.info("Sonicare %s seen (rssi=%s)", device.address, adv.rssi)

    battery: int | None = None
    if CONFIG.connect_for_battery:
        try:
            battery = await read_battery(device)
        except Exception as err:  # noqa: BLE001 - never let a bad connect kill the loop
            _LOGGER.warning("Battery read failed: %s", err)

    await publish_present(ha, CONFIG.entity_prefix, adv, battery)


async def main() -> None:
    logging.basicConfig(
        level=_LOG_LEVELS.get(CONFIG.log_level, logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if not CONFIG.token:
        _LOGGER.error(
            "SUPERVISOR_TOKEN missing — is 'homeassistant_api: true' set in config.yaml?"
        )

    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    async with aiohttp.ClientSession() as session:
        ha = HomeAssistant(CONFIG, session)
        _LOGGER.info(
            "Sonicare bridge started (mac=%s, interval=%ss)",
            CONFIG.mac or "<discovery mode>",
            CONFIG.scan_interval,
        )
        while not stop.is_set():
            try:
                await run_cycle(ha)
            except Exception as err:  # noqa: BLE001 - keep the container alive
                _LOGGER.exception("Cycle failed: %s", err)
            try:
                await asyncio.wait_for(stop.wait(), timeout=CONFIG.scan_interval)
            except asyncio.TimeoutError:
                pass

    _LOGGER.info("Sonicare bridge stopped")


CONFIG = Config()

if __name__ == "__main__":
    asyncio.run(main())
