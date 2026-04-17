"""Account-type discovery + client factory.

Blueair accounts created with the newer mobile app are NGv2 (AWS). Legacy
accounts auth against the classic REST API. We probe by attempting an NGv2
discovery call first and falling back to the legacy login on 404/401.
"""

from __future__ import annotations

import logging

from ..const import ACCOUNT_AWS, ACCOUNT_LEGACY
from .aws import AwsBlueairClient
from .base import BlueairAuthError, BlueairClient
from .legacy import LegacyBlueairClient

_LOGGER = logging.getLogger(__name__)


async def create_client(
    username: str, password: str, region: str, account_type: str
) -> BlueairClient:
    if account_type == ACCOUNT_AWS:
        return await AwsBlueairClient.login(username, password, region)
    if account_type == ACCOUNT_LEGACY:
        return await LegacyBlueairClient.login(username, password, region)
    raise ValueError(f"Unknown account type: {account_type}")


async def detect_account_type(username: str, password: str, region: str) -> str:
    """Best-effort probe: try NGv2 first (covers 211i Max, HealthProtect,
    DustMagnet) and fall back to legacy Classic.

    Returns ``ACCOUNT_AWS`` or ``ACCOUNT_LEGACY``.
    """
    try:
        client = await AwsBlueairClient.login(username, password, region)
        await client.close()
        return ACCOUNT_AWS
    except BlueairAuthError as err:
        _LOGGER.debug("NGv2 login failed (%s), trying legacy", err)
    try:
        client = await LegacyBlueairClient.login(username, password, region)
        await client.close()
        return ACCOUNT_LEGACY
    except BlueairAuthError as err:
        raise BlueairAuthError("Credentials rejected by both NGv2 and legacy APIs") from err
