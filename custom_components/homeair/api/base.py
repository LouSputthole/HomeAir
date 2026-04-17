"""Abstract Blueair client + device interfaces.

Both transport implementations (AWS NGv2 and legacy REST) implement
``BlueairClient`` and produce ``BlueairDevice`` handles. The HA layer depends
only on these abstractions.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Self

from .models import DeviceInfo, DeviceState, FanMode

StateListener = Callable[[DeviceState], Awaitable[None]]


class BlueairAuthError(Exception):
    """Raised when credentials are rejected or a token cannot be refreshed."""


class BlueairTransportError(Exception):
    """Raised on network / transport failures (retryable)."""


class BlueairDevice(ABC):
    """A single purifier, scoped to a client session."""

    info: DeviceInfo

    @abstractmethod
    async def refresh(self) -> DeviceState:
        """Fetch the current state from the upstream."""

    @abstractmethod
    async def set_power(self, on: bool) -> None: ...

    @abstractmethod
    async def set_fan_speed(self, speed: int) -> None: ...

    @abstractmethod
    async def set_mode(self, mode: FanMode) -> None: ...

    @abstractmethod
    async def set_night_mode(self, enabled: bool) -> None: ...

    @abstractmethod
    async def set_child_lock(self, enabled: bool) -> None: ...

    @abstractmethod
    async def set_led_brightness(self, level: int) -> None: ...

    async def reset_filter(self) -> None:
        """Optional: not every model supports remote filter-life reset."""
        raise NotImplementedError


class BlueairClient(ABC):
    """Top-level account session."""

    @classmethod
    @abstractmethod
    async def login(cls, username: str, password: str, region: str) -> Self: ...

    @abstractmethod
    async def close(self) -> None: ...

    @abstractmethod
    async def list_devices(self) -> list[BlueairDevice]: ...

    @abstractmethod
    @asynccontextmanager
    async def subscribe(
        self, device: BlueairDevice, on_update: StateListener
    ) -> AsyncIterator[None]:
        """Push-update subscription. Legacy clients may implement this via polling."""
        yield  # pragma: no cover - overridden
