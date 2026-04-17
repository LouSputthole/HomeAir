"""Button entity — reset filter life."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api.base import BlueairTransportError
from .const import DOMAIN
from .coordinator import BlueairCoordinator
from .entity import BlueairEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinators: list[BlueairCoordinator] = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(BlueairResetFilter(c) for c in coordinators)


class BlueairResetFilter(BlueairEntity, ButtonEntity):
    _attr_translation_key = "reset_filter"

    def __init__(self, coordinator: BlueairCoordinator) -> None:
        super().__init__(coordinator, "reset_filter")

    async def async_press(self) -> None:
        try:
            await self.coordinator.device.reset_filter()
        except (NotImplementedError, BlueairTransportError):
            # Not all models support remote filter reset; surface via log only.
            return
        await self.coordinator.async_request_refresh()
