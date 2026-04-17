"""Normalized domain models shared across Blueair API families.

The two Blueair API families (Classic REST and NGv2 AWS IoT) return very
different payloads. We normalize them into these dataclasses so the Home
Assistant entity layer never has to care which transport produced the data.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum


class AccountType(StrEnum):
    AWS = "aws"
    LEGACY = "legacy"


class FanMode(StrEnum):
    AUTO = "auto"
    MANUAL = "manual"
    NIGHT = "night"


@dataclass(slots=True, frozen=True)
class DeviceInfo:
    device_id: str
    name: str
    model: str
    mac: str | None = None
    firmware: str | None = None
    serial: str | None = None
    account_type: AccountType = AccountType.AWS
    # Free-form bag of account-type specific identifiers (thing name, uuid, etc.)
    raw: dict[str, object] = field(default_factory=dict)


@dataclass(slots=True)
class SensorReading:
    pm1: float | None = None
    pm2_5: float | None = None
    pm10: float | None = None
    voc: float | None = None
    tvoc: float | None = None
    co2: float | None = None
    temperature_c: float | None = None
    humidity_pct: float | None = None
    wifi_rssi: int | None = None


@dataclass(slots=True)
class DeviceState:
    device_id: str
    online: bool = False
    power: bool = False
    fan_speed: int = 0  # 0..N (N depends on model)
    fan_speed_max: int = 3
    mode: FanMode = FanMode.MANUAL
    night_mode: bool = False
    child_lock: bool = False
    led_brightness: int = 0  # 0..4
    filter_life_pct: int | None = None
    filter_usage_hours: int | None = None
    sensors: SensorReading = field(default_factory=SensorReading)
    last_update: datetime | None = None
    raw: dict[str, object] = field(default_factory=dict)

    def merge(self, other: "DeviceState") -> "DeviceState":
        """Return a new state with non-default values from `other` overlayed."""
        merged = DeviceState(
            device_id=self.device_id,
            online=other.online or self.online,
            power=other.power if other.power != self.power else self.power,
            fan_speed=other.fan_speed if other.fan_speed else self.fan_speed,
            fan_speed_max=other.fan_speed_max or self.fan_speed_max,
            mode=other.mode if other.mode else self.mode,
            night_mode=other.night_mode if other.night_mode else self.night_mode,
            child_lock=other.child_lock if other.child_lock else self.child_lock,
            led_brightness=other.led_brightness
            if other.led_brightness is not None
            else self.led_brightness,
            filter_life_pct=(
                other.filter_life_pct
                if other.filter_life_pct is not None
                else self.filter_life_pct
            ),
            filter_usage_hours=(
                other.filter_usage_hours
                if other.filter_usage_hours is not None
                else self.filter_usage_hours
            ),
            sensors=_merge_sensors(self.sensors, other.sensors),
            last_update=other.last_update or self.last_update,
            raw={**self.raw, **other.raw},
        )
        return merged


def _merge_sensors(a: SensorReading, b: SensorReading) -> SensorReading:
    return SensorReading(
        pm1=b.pm1 if b.pm1 is not None else a.pm1,
        pm2_5=b.pm2_5 if b.pm2_5 is not None else a.pm2_5,
        pm10=b.pm10 if b.pm10 is not None else a.pm10,
        voc=b.voc if b.voc is not None else a.voc,
        tvoc=b.tvoc if b.tvoc is not None else a.tvoc,
        co2=b.co2 if b.co2 is not None else a.co2,
        temperature_c=b.temperature_c if b.temperature_c is not None else a.temperature_c,
        humidity_pct=b.humidity_pct if b.humidity_pct is not None else a.humidity_pct,
        wifi_rssi=b.wifi_rssi if b.wifi_rssi is not None else a.wifi_rssi,
    )
