"""Legacy Blueair REST client (Classic & Sense+ family).

Models covered: Pure 211, Pure 211+, Pure 121, Classic 280i / 480i / 680i,
Sense+.

Auth flow:
  1. GET  /v2/user/<email>/login/      (Basic auth using md5(password))
     -> returns ``X-AUTH-TOKEN`` header; also gives per-user API host.
  2. GET  /v2/owner/<user>/device/     -> list devices
  3. GET  /v2/device/<uuid>/attributes/current/
  4. GET  /v2/device/<uuid>/datapoint/0:last:0:0:0/current/   -> sensors

Writes:
  POST /v2/device/<uuid>/attribute/<name>/   { "currentValue": "...", "scope": "device" }
"""

from __future__ import annotations

import base64
import hashlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Any, Self

import aiohttp

from ..const import LEGACY_API_BASE
from .base import (
    BlueairAuthError,
    BlueairClient,
    BlueairDevice,
    BlueairTransportError,
    StateListener,
)
from .models import AccountType, DeviceInfo, DeviceState, FanMode, SensorReading

_LOGGER = logging.getLogger(__name__)


class LegacyBlueairClient(BlueairClient):
    def __init__(
        self,
        session: aiohttp.ClientSession,
        *,
        base_url: str,
        username: str,
        auth_token: str,
    ) -> None:
        self._session = session
        self._base = base_url.rstrip("/")
        self._username = username
        self._auth_token = auth_token
        self._owned_session = False

    @classmethod
    async def login(cls, username: str, password: str, region: str) -> Self:
        session = aiohttp.ClientSession()
        base = LEGACY_API_BASE[region]
        # Blueair Classic uses md5(password) as the basic-auth password.
        pw_md5 = hashlib.md5(password.encode("utf-8")).hexdigest()
        creds = base64.b64encode(f"{username}:{pw_md5}".encode()).decode()
        try:
            async with session.get(
                f"{base}/v2/user/{username}/login/",
                headers={
                    "Authorization": f"Basic {creds}",
                    "X-API-KEY-TOKEN": "eyJhbGciOiJIUzI1NiJ9."
                    "eyJncmFudGVlIjoiYmx1ZWFpciIsImlhdCI6MTQ1MzEyNTYzNS"
                    "widmFsaWRpdHkiOi0xLCJqdGkiOiJkNmY3OGE1Ni1iMmNkLTQ5"
                    "YmYtYmQ2NC1hOTc0NzQ1MjMxMDUiLCJwZXJtaXNzaW9ucyI6WyJhbGwiXSwicXVvdGEiOi0x"
                    "LCJyYXRlTGltaXQiOi0xfQ.NgY3CmQXT2LRk2_mKMIDogx3EJj9EDhi4X2GJlh_1f0",
                },
            ) as resp:
                if resp.status in (401, 403):
                    await session.close()
                    raise BlueairAuthError("Invalid Blueair legacy credentials")
                resp.raise_for_status()
                token = resp.headers.get("X-AUTH-TOKEN")
                if not token:
                    await session.close()
                    raise BlueairAuthError("Missing X-AUTH-TOKEN in login response")
        except aiohttp.ClientError as err:
            await session.close()
            raise BlueairTransportError(str(err)) from err

        client = cls(session, base_url=base, username=username, auth_token=token)
        client._owned_session = True
        return client

    async def close(self) -> None:
        if self._owned_session:
            await self._session.close()

    # ------------------------------------------------------------------ util

    @property
    def _headers(self) -> dict[str, str]:
        return {
            "X-AUTH-TOKEN": self._auth_token,
            "X-API-KEY-TOKEN": "legacy",
            "Accept": "application/json",
        }

    async def _get(self, path: str) -> Any:
        async with self._session.get(f"{self._base}{path}", headers=self._headers) as resp:
            if resp.status in (401, 403):
                raise BlueairAuthError("Legacy token rejected")
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _post(self, path: str, body: dict[str, Any]) -> None:
        async with self._session.post(
            f"{self._base}{path}",
            headers={**self._headers, "Content-Type": "application/json"},
            json=body,
        ) as resp:
            if resp.status in (401, 403):
                raise BlueairAuthError("Legacy token rejected")
            resp.raise_for_status()

    # ------------------------------------------------------------------ API

    async def list_devices(self) -> list[BlueairDevice]:
        data = await self._get(f"/v2/owner/{self._username}/device/")
        out: list[BlueairDevice] = []
        for dev in data or []:
            info = DeviceInfo(
                device_id=str(dev.get("uuid")),
                name=str(dev.get("name") or "Blueair"),
                model=str(dev.get("compatibility") or dev.get("model") or "classic"),
                mac=dev.get("mac"),
                firmware=dev.get("firmware"),
                account_type=AccountType.LEGACY,
                raw=dev,
            )
            out.append(LegacyBlueairDevice(self, info))
        return out

    @asynccontextmanager
    async def subscribe(
        self, device: BlueairDevice, on_update: StateListener
    ) -> AsyncIterator[None]:
        """Legacy has no push channel; the coordinator polls refresh()."""
        yield


class LegacyBlueairDevice(BlueairDevice):
    _ATTRS = {"fan_speed", "mode", "brightness", "child_lock", "night_mode", "filter_status"}

    def __init__(self, client: LegacyBlueairClient, info: DeviceInfo) -> None:
        self.info = info
        self._client = client

    async def refresh(self) -> DeviceState:
        attrs = await self._client._get(f"/v2/device/{self.info.device_id}/attributes/current/")
        data = await self._client._get(
            f"/v2/device/{self.info.device_id}/datapoint/0:last:0:0:0/current/"
        )
        return _state_from_legacy(self.info.device_id, attrs or [], data or {})

    async def _set_attr(self, name: str, value: str) -> None:
        await self._client._post(
            f"/v2/device/{self.info.device_id}/attribute/{name}/",
            {"currentValue": value, "scope": "device", "defaultValue": value, "name": name},
        )

    async def set_power(self, on: bool) -> None:
        # Classic has no discrete power; fan_speed=0 is off.
        await self._set_attr("fan_speed", "1" if on else "0")

    async def set_fan_speed(self, speed: int) -> None:
        await self._set_attr("fan_speed", str(max(0, min(speed, 3))))

    async def set_mode(self, mode: FanMode) -> None:
        await self._set_attr("mode", mode.value)

    async def set_night_mode(self, enabled: bool) -> None:
        await self._set_attr("night_mode", "1" if enabled else "0")

    async def set_child_lock(self, enabled: bool) -> None:
        await self._set_attr("child_lock", "1" if enabled else "0")

    async def set_led_brightness(self, level: int) -> None:
        await self._set_attr("brightness", str(max(0, min(level, 4))))


def _state_from_legacy(
    device_id: str, attrs: list[dict[str, Any]], datapoints: dict[str, Any]
) -> DeviceState:
    attr_map = {a.get("name"): a.get("currentValue") for a in attrs if isinstance(a, dict)}

    def _int(name: str) -> int:
        try:
            return int(attr_map.get(name) or 0)
        except (TypeError, ValueError):
            return 0

    def _bool(name: str) -> bool:
        return str(attr_map.get(name, "0")).lower() in ("1", "true", "on")

    fan_speed = _int("fan_speed")
    mode_raw = str(attr_map.get("mode", "manual")).lower()
    mode = FanMode.AUTO if mode_raw == "auto" else (
        FanMode.NIGHT if mode_raw == "night" else FanMode.MANUAL
    )

    # Datapoints: blueair returns ["time","pm","pm10","tmp","hum","co2","voc","allpollu"]
    sensors_hdr: list[str] = list(datapoints.get("sensors", []) or [])
    rows: list[list[Any]] = list(datapoints.get("datapoints", []) or [])
    latest = rows[-1] if rows else []
    idx = {name: i for i, name in enumerate(sensors_hdr)}

    def _dp(name: str) -> float | None:
        i = idx.get(name)
        if i is None or i >= len(latest):
            return None
        try:
            return float(latest[i])
        except (TypeError, ValueError):
            return None

    return DeviceState(
        device_id=device_id,
        online=True,
        power=fan_speed > 0,
        fan_speed=fan_speed,
        fan_speed_max=3,
        mode=mode,
        night_mode=_bool("night_mode"),
        child_lock=_bool("child_lock"),
        led_brightness=_int("brightness"),
        filter_life_pct=(100 - _int("filter_status")) if "filter_status" in attr_map else None,
        sensors=SensorReading(
            pm2_5=_dp("pm"),
            pm10=_dp("pm10"),
            voc=_dp("voc"),
            co2=_dp("co2"),
            temperature_c=_dp("tmp"),
            humidity_pct=_dp("hum"),
        ),
        last_update=datetime.now(UTC),
        raw={"attrs": attr_map, "datapoints_hdr": sensors_hdr, "latest": latest},
    )
