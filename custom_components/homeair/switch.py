"""Switch entities — child lock, night mode."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import (
    SwitchEntity,
    SwitchEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import BlueairDevice
from .api.models import DeviceState
from .const import DOMAIN
from .coordinator import BlueairCoordinator
from .entity import BlueairEntity


@dataclass(frozen=True, kw_only=True)
class BlueairSwitchDescription(SwitchEntityDescription):
    value_fn: Callable[[DeviceState], bool]
    set_fn: Callable[[BlueairDevice, bool], Awaitable[None]]


SWITCHES: tuple[BlueairSwitchDescription, ...] = (
    BlueairSwitchDescription(
        key="child_lock",
        translation_key="child_lock",
        value_fn=lambda s: s.child_lock,
        set_fn=lambda d, v: d.set_child_lock(v),
    ),
    BlueairSwitchDescription(
        key="night_mode",
        translation_key="night_mode",
        value_fn=lambda s: s.night_mode,
        set_fn=lambda d, v: d.set_night_mode(v),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinators: list[BlueairCoordinator] = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(BlueairSwitch(c, d) for c in coordinators for d in SWITCHES)


class BlueairSwitch(BlueairEntity, SwitchEntity):
    entity_description: BlueairSwitchDescription

    def __init__(
        self, coordinator: BlueairCoordinator, description: BlueairSwitchDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        if self.coordinator.data is None:
            return None
        return self.entity_description.value_fn(self.coordinator.data)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.entity_description.set_fn(self.coordinator.device, True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.entity_description.set_fn(self.coordinator.device, False)
        await self.coordinator.async_request_refresh()
