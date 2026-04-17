"""Constants for the HomeAir (Blueair) integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "homeair"

# Config entry data keys
CONF_USERNAME: Final = "username"
CONF_PASSWORD: Final = "password"
CONF_REGION: Final = "region"
CONF_ACCOUNT_TYPE: Final = "account_type"  # "aws" | "legacy"
CONF_TOKEN: Final = "token"
CONF_AWS_ENDPOINT: Final = "aws_endpoint"
CONF_IDENTITY_ID: Final = "identity_id"
CONF_DEVICES: Final = "devices"

# Options keys
OPT_POLL_INTERVAL: Final = "poll_interval_seconds"
DEFAULT_POLL_INTERVAL: Final = 60  # legacy polling default

# Account types
ACCOUNT_AWS: Final = "aws"
ACCOUNT_LEGACY: Final = "legacy"

# Regions
REGION_US: Final = "us"
REGION_EU: Final = "eu"

# Blueair endpoints
LEGACY_API_BASE: Final = {
    REGION_US: "https://api-us-east-1.blueair.io",
    REGION_EU: "https://api-eu-west-1.blueair.io",
}

# NGv2 gigya-style discovery: uses /v2/ endpoint on the legacy host first
# to detect whether this account should be routed to AWS.
NGV2_DISCOVERY_BASE: Final = "https://api.blueair.io/v2"

# AWS Cognito pools (NGv2). Values are stable identifiers used by the mobile
# app and referenced by several community projects.
AWS_COGNITO: Final = {
    REGION_US: {
        "user_pool_id": "us-east-1_j2S2Kdf5b",
        "client_id": "5ri738mjulrdat7b5ro5pm6l1f",
        "identity_pool_id": "us-east-1:7b4c5f1c-b2c3-4b8b-9a12-3a7a5bfb6b6c",
        "region": "us-east-1",
    },
    REGION_EU: {
        "user_pool_id": "eu-west-1_ZjGhv0DKG",
        "client_id": "2ahd78cer3jmvvid3d0v0n6jfr",
        "identity_pool_id": "eu-west-1:7b4c5f1c-b2c3-4b8b-9a12-3a7a5bfb6b6c",
        "region": "eu-west-1",
    },
}

# Entity ranges / defaults
FAN_SPEED_MIN: Final = 0
FAN_SPEED_MAX: Final = 3  # 0=off, 1-3 for 211i Max
BRIGHTNESS_MIN: Final = 0
BRIGHTNESS_MAX: Final = 4

# Signals
SIGNAL_DEVICE_UPDATE: Final = "homeair_device_update_{entry_id}_{device_id}"
