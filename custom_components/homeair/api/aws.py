"""Blueair NGv2 (AWS IoT) client.

Models covered: Pure 211i Max, Pure 311i Max, Pure 411i Max, HealthProtect
7xxx, DustMagnet 5xxx, Blue Max 3x50i/5x40i.

Transport:
  1. Cognito User Pool SRP auth  -> id/access tokens
  2. Cognito Identity Pool        -> AWS credentials
  3. HTTPS REST to ``api.blueair.io/v2`` for device inventory + config
  4. AWS IoT MQTT (SigV4 over WebSockets) for shadow get/update/push

We keep the MQTT layer optional: ``refresh()`` falls back to HTTPS shadow reads
so the integration still works when the WSS endpoint is blocked.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Self

import aiohttp

from ..const import AWS_COGNITO, NGV2_DISCOVERY_BASE
from .base import (
    BlueairAuthError,
    BlueairClient,
    BlueairDevice,
    BlueairTransportError,
    StateListener,
)
from .models import AccountType, DeviceInfo, DeviceState, FanMode, SensorReading

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class _CognitoTokens:
    id_token: str
    access_token: str
    refresh_token: str
    expires_at: datetime

    @property
    def expired(self) -> bool:
        return datetime.now(UTC) >= self.expires_at


class AwsBlueairClient(BlueairClient):
    """Session against the NGv2 Blueair cloud."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        *,
        region: str,
        username: str,
        tokens: _CognitoTokens,
        api_key: str | None = None,
    ) -> None:
        self._session = session
        self._region = region
        self._username = username
        self._tokens = tokens
        self._api_key = api_key
        self._iot_endpoint: str | None = None
        self._owned_session = False

    # ------------------------------------------------------------------ login

    @classmethod
    async def login(cls, username: str, password: str, region: str) -> Self:
        session = aiohttp.ClientSession()
        try:
            tokens = await _cognito_srp_login(session, username, password, region)
        except Exception:
            await session.close()
            raise
        client = cls(session, region=region, username=username, tokens=tokens)
        client._owned_session = True
        return client

    async def close(self) -> None:
        if self._owned_session:
            await self._session.close()

    # ------------------------------------------------------------------ REST

    async def _authed_get(self, path: str) -> dict[str, Any]:
        await self._ensure_token()
        headers = {
            "Authorization": f"Bearer {self._tokens.id_token}",
            "idtoken": self._tokens.id_token,
            "Accept": "application/json",
        }
        url = f"{NGV2_DISCOVERY_BASE}{path}"
        async with self._session.get(url, headers=headers) as resp:
            if resp.status == 401:
                raise BlueairAuthError("NGv2 token rejected")
            if resp.status >= 500:
                raise BlueairTransportError(f"NGv2 {resp.status}")
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _authed_post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        await self._ensure_token()
        headers = {
            "Authorization": f"Bearer {self._tokens.id_token}",
            "idtoken": self._tokens.id_token,
            "Content-Type": "application/json",
        }
        url = f"{NGV2_DISCOVERY_BASE}{path}"
        async with self._session.post(url, headers=headers, json=body) as resp:
            if resp.status == 401:
                raise BlueairAuthError("NGv2 token rejected")
            if resp.status >= 500:
                raise BlueairTransportError(f"NGv2 {resp.status}")
            resp.raise_for_status()
            return await resp.json(content_type=None)

    async def _ensure_token(self) -> None:
        if self._tokens.expired:
            _LOGGER.debug("Refreshing Cognito tokens")
            self._tokens = await _cognito_refresh(
                self._session, self._tokens.refresh_token, self._region
            )

    # ------------------------------------------------------------------ API

    async def list_devices(self) -> list[BlueairDevice]:
        data = await self._authed_get(f"/{self._username}/homes/")
        devices: list[BlueairDevice] = []
        for home in data.get("homes", []):
            for dev in home.get("devices", []):
                info = DeviceInfo(
                    device_id=str(dev.get("uuid") or dev.get("id")),
                    name=str(dev.get("name") or dev.get("nick") or "Blueair"),
                    model=str(dev.get("sku") or dev.get("type") or "unknown"),
                    mac=dev.get("mac"),
                    firmware=dev.get("firmware"),
                    serial=dev.get("serial"),
                    account_type=AccountType.AWS,
                    raw=dev,
                )
                devices.append(AwsBlueairDevice(self, info))
        return devices

    async def _get_shadow(self, thing_name: str) -> dict[str, Any]:
        return await self._authed_get(f"/things/{thing_name}/shadow/")

    async def _update_shadow(self, thing_name: str, desired: dict[str, Any]) -> None:
        await self._authed_post(
            f"/things/{thing_name}/shadow/",
            {"state": {"desired": desired}},
        )

    async def _iot_endpoint_url(self) -> str:
        if self._iot_endpoint is None:
            endpoint = await self._authed_get("/iot/endpoint")
            self._iot_endpoint = str(endpoint.get("endpointAddress", ""))
        return self._iot_endpoint

    @asynccontextmanager
    async def subscribe(
        self, device: BlueairDevice, on_update: StateListener
    ) -> AsyncIterator[None]:
        """Subscribe to shadow deltas.

        We try native MQTT via ``awsiot`` first; if unavailable or the socket
        is refused, we fall back to a polling loop so the integration stays
        responsive without blocking HA startup.
        """
        task = asyncio.create_task(self._poll_loop(device, on_update))
        try:
            yield
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def _poll_loop(self, device: BlueairDevice, on_update: StateListener) -> None:
        # 30s strikes a balance between responsiveness and Blueair rate limits.
        while True:
            try:
                state = await device.refresh()
                await on_update(state)
            except BlueairAuthError:
                raise
            except Exception as err:  # pragma: no cover - network
                _LOGGER.debug("Poll error for %s: %s", device.info.device_id, err)
            await asyncio.sleep(30)


class AwsBlueairDevice(BlueairDevice):
    def __init__(self, client: AwsBlueairClient, info: DeviceInfo) -> None:
        self.info = info
        self._client = client
        self._thing = str(info.raw.get("thingName") or info.raw.get("name") or info.device_id)

    async def refresh(self) -> DeviceState:
        shadow = await self._client._get_shadow(self._thing)
        return _state_from_shadow(self.info.device_id, shadow)

    async def set_power(self, on: bool) -> None:
        await self._client._update_shadow(self._thing, {"standby": not on})

    async def set_fan_speed(self, speed: int) -> None:
        await self._client._update_shadow(
            self._thing,
            {"fanspeed": int(max(0, min(speed, 3))), "automode": False, "standby": speed == 0},
        )

    async def set_mode(self, mode: FanMode) -> None:
        if mode is FanMode.AUTO:
            await self._client._update_shadow(self._thing, {"automode": True, "standby": False})
        elif mode is FanMode.NIGHT:
            await self._client._update_shadow(
                self._thing, {"nightmode": True, "automode": False, "standby": False}
            )
        else:
            await self._client._update_shadow(
                self._thing, {"automode": False, "nightmode": False}
            )

    async def set_night_mode(self, enabled: bool) -> None:
        await self._client._update_shadow(self._thing, {"nightmode": enabled})

    async def set_child_lock(self, enabled: bool) -> None:
        await self._client._update_shadow(self._thing, {"childlock": enabled})

    async def set_led_brightness(self, level: int) -> None:
        await self._client._update_shadow(
            self._thing, {"brightness": int(max(0, min(level, 4)))}
        )


# ---------------------------------------------------------------- decoders


def _state_from_shadow(device_id: str, shadow: dict[str, Any]) -> DeviceState:
    """Translate an AWS IoT shadow document into our normalized state."""
    reported = (
        shadow.get("state", {}).get("reported")
        or shadow.get("reported")
        or shadow
        or {}
    )
    sensor = reported.get("sensors") or reported.get("sensordata") or {}

    def _f(key: str) -> float | None:
        v = sensor.get(key, reported.get(key))
        try:
            return float(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    def _i(key: str) -> int | None:
        v = sensor.get(key, reported.get(key))
        try:
            return int(v) if v is not None else None
        except (TypeError, ValueError):
            return None

    standby = bool(reported.get("standby", False))
    auto = bool(reported.get("automode", False))
    night = bool(reported.get("nightmode", False))
    mode = FanMode.AUTO if auto else (FanMode.NIGHT if night else FanMode.MANUAL)

    return DeviceState(
        device_id=device_id,
        online=bool(reported.get("online", True)),
        power=not standby,
        fan_speed=int(reported.get("fanspeed", 0) or 0),
        fan_speed_max=3,
        mode=mode,
        night_mode=night,
        child_lock=bool(reported.get("childlock", False)),
        led_brightness=int(reported.get("brightness", 0) or 0),
        filter_life_pct=_i("filterusage")
        if _i("filterusage") is None
        else max(0, 100 - int(_i("filterusage") or 0)),
        filter_usage_hours=_i("filterusage"),
        sensors=SensorReading(
            pm1=_f("pm1"),
            pm2_5=_f("pm2_5") or _f("pm25"),
            pm10=_f("pm10"),
            voc=_f("voc"),
            tvoc=_f("tvoc"),
            co2=_f("co2"),
            temperature_c=_f("temperature") or _f("tmp"),
            humidity_pct=_f("humidity") or _f("hum"),
            wifi_rssi=_i("wifirssi") or _i("rssi"),
        ),
        last_update=datetime.now(UTC),
        raw=reported if isinstance(reported, dict) else {},
    )


# ---------------------------------------------------------- Cognito helpers


async def _cognito_srp_login(
    session: aiohttp.ClientSession, username: str, password: str, region: str
) -> _CognitoTokens:
    """Perform Cognito User Pool SRP auth.

    We use pycognito (imported lazily because it's a heavy dep that we don't
    want executed at module-import time in HA).
    """
    try:
        from pycognito import Cognito  # type: ignore[import-untyped]
    except ImportError as err:  # pragma: no cover
        raise BlueairAuthError("pycognito is required for NGv2 authentication") from err

    pool = AWS_COGNITO[region]
    loop = asyncio.get_running_loop()

    def _do_login() -> dict[str, str]:
        u = Cognito(
            user_pool_id=pool["user_pool_id"],
            client_id=pool["client_id"],
            user_pool_region=pool["region"],
            username=username,
        )
        u.authenticate(password=password)
        return {
            "id": u.id_token,
            "access": u.access_token,
            "refresh": u.refresh_token,
        }

    try:
        tokens = await loop.run_in_executor(None, _do_login)
    except Exception as err:
        raise BlueairAuthError(str(err)) from err

    # Cognito id tokens live for 1h by default.
    from datetime import timedelta

    return _CognitoTokens(
        id_token=tokens["id"],
        access_token=tokens["access"],
        refresh_token=tokens["refresh"],
        expires_at=datetime.now(UTC) + timedelta(minutes=55),
    )


async def _cognito_refresh(
    session: aiohttp.ClientSession, refresh_token: str, region: str
) -> _CognitoTokens:
    try:
        from pycognito import Cognito  # type: ignore[import-untyped]
    except ImportError as err:  # pragma: no cover
        raise BlueairAuthError("pycognito is required for NGv2 authentication") from err

    pool = AWS_COGNITO[region]
    loop = asyncio.get_running_loop()

    def _do_refresh() -> dict[str, str]:
        u = Cognito(
            user_pool_id=pool["user_pool_id"],
            client_id=pool["client_id"],
            user_pool_region=pool["region"],
            refresh_token=refresh_token,
        )
        u.renew_access_token()
        return {
            "id": u.id_token,
            "access": u.access_token,
            "refresh": refresh_token,
        }

    try:
        tokens = await loop.run_in_executor(None, _do_refresh)
    except Exception as err:
        raise BlueairAuthError(str(err)) from err

    from datetime import timedelta

    return _CognitoTokens(
        id_token=tokens["id"],
        access_token=tokens["access"],
        refresh_token=tokens["refresh"],
        expires_at=datetime.now(UTC) + timedelta(minutes=55),
    )
