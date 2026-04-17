"""Shared entity base for HomeAir."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo as HADeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import BlueairCoordinator


class BlueairEntity(CoordinatorEntity[BlueairCoordinator]):
    """Base class wiring device registry info."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: BlueairCoordinator, key: str) -> None:
        super().__init__(coordinator)
        info = coordinator.device.info
        self._attr_unique_id = f"{info.device_id}_{key}"
        self._attr_device_info = HADeviceInfo(
            identifiers={(DOMAIN, info.device_id)},
            manufacturer="Blueair",
            model=info.model,
            name=info.name,
            sw_version=info.firmware,
            serial_number=info.serial,
        )

    @property
    def available(self) -> bool:
        return super().available and (self.coordinator.data is not None and self.coordinator.data.online)
