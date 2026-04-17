"""Per-device DataUpdateCoordinator."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BlueairClient, BlueairDevice, DeviceState
from .api.base import BlueairAuthError, BlueairTransportError
from .const import DEFAULT_POLL_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class BlueairCoordinator(DataUpdateCoordinator[DeviceState]):
    """Coordinator that owns refresh cadence + state merging for one device."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: BlueairClient,
        device: BlueairDevice,
        *,
        poll_interval: int = DEFAULT_POLL_INTERVAL,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}:{device.info.device_id}",
            update_interval=timedelta(seconds=poll_interval),
        )
        self.client = client
        self.device = device

    async def _async_update_data(self) -> DeviceState:
        try:
            state = await self.device.refresh()
        except BlueairAuthError as err:
            raise UpdateFailed(f"auth: {err}") from err
        except BlueairTransportError as err:
            raise UpdateFailed(f"transport: {err}") from err
        if self.data is not None:
            state = self.data.merge(state)
        return state

    async def async_push_update(self, state: DeviceState) -> None:
        """Merge a push-delivered shadow delta into cached state."""
        merged = state if self.data is None else self.data.merge(state)
        self.async_set_updated_data(merged)
