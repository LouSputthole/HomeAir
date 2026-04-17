"""Fan entity — the main control surface for a Blueair purifier."""

from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util.percentage import (
    percentage_to_ranged_value,
    ranged_value_to_percentage,
)

from .api.models import FanMode
from .const import DOMAIN
from .coordinator import BlueairCoordinator
from .entity import BlueairEntity

PRESET_AUTO = "auto"
PRESET_NIGHT = "night"
PRESET_MANUAL = "manual"


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinators: list[BlueairCoordinator] = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(BlueairFan(c) for c in coordinators)


class BlueairFan(BlueairEntity, FanEntity):
    _attr_translation_key = "purifier"
    _attr_preset_modes = [PRESET_AUTO, PRESET_MANUAL, PRESET_NIGHT]
    _attr_supported_features = (
        FanEntityFeature.SET_SPEED
        | FanEntityFeature.PRESET_MODE
        | FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
    )

    def __init__(self, coordinator: BlueairCoordinator) -> None:
        super().__init__(coordinator, "fan")
        self._attr_name = None  # use device name
        self._speed_range = (1, coordinator.device.info.raw.get("fan_speed_max", 3) or 3)

    @property
    def is_on(self) -> bool | None:
        return bool(self.coordinator.data and self.coordinator.data.power)

    @property
    def percentage(self) -> int | None:
        state = self.coordinator.data
        if not state or state.fan_speed == 0:
            return 0
        return ranged_value_to_percentage((1, state.fan_speed_max), state.fan_speed)

    @property
    def preset_mode(self) -> str | None:
        state = self.coordinator.data
        if not state:
            return None
        if state.mode is FanMode.AUTO:
            return PRESET_AUTO
        if state.mode is FanMode.NIGHT:
            return PRESET_NIGHT
        return PRESET_MANUAL

    async def async_set_percentage(self, percentage: int) -> None:
        state = self.coordinator.data
        max_speed = state.fan_speed_max if state else 3
        if percentage == 0:
            await self.coordinator.device.set_power(False)
        else:
            speed = int(percentage_to_ranged_value((1, max_speed), percentage))
            await self.coordinator.device.set_fan_speed(max(1, speed))
        await self.coordinator.async_request_refresh()

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        mode = {
            PRESET_AUTO: FanMode.AUTO,
            PRESET_MANUAL: FanMode.MANUAL,
            PRESET_NIGHT: FanMode.NIGHT,
        }[preset_mode]
        await self.coordinator.device.set_mode(mode)
        await self.coordinator.async_request_refresh()

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        await self.coordinator.device.set_power(True)
        if percentage is not None:
            await self.async_set_percentage(percentage)
        if preset_mode is not None:
            await self.async_set_preset_mode(preset_mode)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.device.set_power(False)
        await self.coordinator.async_request_refresh()
