"""Number entity — LED brightness."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import BRIGHTNESS_MAX, BRIGHTNESS_MIN, DOMAIN
from .coordinator import BlueairCoordinator
from .entity import BlueairEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinators: list[BlueairCoordinator] = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(BlueairBrightness(c) for c in coordinators)


class BlueairBrightness(BlueairEntity, NumberEntity):
    _attr_translation_key = "led_brightness"
    _attr_native_min_value = BRIGHTNESS_MIN
    _attr_native_max_value = BRIGHTNESS_MAX
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator: BlueairCoordinator) -> None:
        super().__init__(coordinator, "led_brightness")

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        return self.coordinator.data.led_brightness

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.device.set_led_brightness(int(value))
        await self.coordinator.async_request_refresh()
