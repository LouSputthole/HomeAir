"""HomeAir — Blueair Home Assistant integration."""

from __future__ import annotations

import logging

_LOGGER = logging.getLogger(__name__)

try:
    # HA is unavailable in unit-test environments; guard the import so that
    # pure-Python decoder tests can run without pulling the full HA stack.
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
    from homeassistant.core import HomeAssistant
    from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
except ImportError:  # pragma: no cover - only hit outside HA
    _HA_AVAILABLE = False
else:
    _HA_AVAILABLE = True


if _HA_AVAILABLE:
    from typing import Any

    from .api import create_client
    from .api.base import BlueairAuthError, BlueairClient, BlueairTransportError
    from .const import (
        CONF_ACCOUNT_TYPE,
        CONF_REGION,
        DEFAULT_POLL_INTERVAL,
        DOMAIN,
        OPT_POLL_INTERVAL,
    )
    from .coordinator import BlueairCoordinator

    PLATFORMS: list[Platform] = [
        Platform.FAN,
        Platform.SENSOR,
        Platform.SWITCH,
        Platform.NUMBER,
        Platform.BUTTON,
    ]

    async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
        data: dict[str, Any] = dict(entry.data)
        try:
            client: BlueairClient = await create_client(
                data[CONF_USERNAME],
                data[CONF_PASSWORD],
                data[CONF_REGION],
                data[CONF_ACCOUNT_TYPE],
            )
        except BlueairAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except BlueairTransportError as err:
            raise ConfigEntryNotReady(str(err)) from err

        try:
            devices = await client.list_devices()
        except BlueairAuthError as err:
            await client.close()
            raise ConfigEntryAuthFailed(str(err)) from err
        except BlueairTransportError as err:
            await client.close()
            raise ConfigEntryNotReady(str(err)) from err

        poll_interval = entry.options.get(OPT_POLL_INTERVAL, DEFAULT_POLL_INTERVAL)
        coordinators: list[BlueairCoordinator] = []
        for dev in devices:
            coord = BlueairCoordinator(hass, client, dev, poll_interval=poll_interval)
            await coord.async_config_entry_first_refresh()
            coordinators.append(coord)

        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinators
        hass.data[DOMAIN].setdefault("_clients", {})[entry.entry_id] = client

        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        entry.async_on_unload(entry.add_update_listener(_async_options_updated))
        return True

    async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
        unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
        if unload_ok:
            hass.data[DOMAIN].pop(entry.entry_id, None)
            client: BlueairClient | None = hass.data[DOMAIN].get("_clients", {}).pop(
                entry.entry_id, None
            )
            if client is not None:
                await client.close()
        return unload_ok

    async def _async_options_updated(hass: HomeAssistant, entry: ConfigEntry) -> None:
        await hass.config_entries.async_reload(entry.entry_id)
