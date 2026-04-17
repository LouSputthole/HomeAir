"""NGv2 (AWS) login + shadow dump.

Usage:
    python -m scripts.spike_aws --username me@example.com --region us
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import json
import sys
from dataclasses import asdict

from custom_components.homeair.api import create_client
from custom_components.homeair.const import ACCOUNT_AWS


async def _run(username: str, password: str, region: str) -> int:
    client = await create_client(username, password, region, ACCOUNT_AWS)
    try:
        devices = await client.list_devices()
        if not devices:
            print("No devices found on account.")
            return 1
        for dev in devices:
            state = await dev.refresh()
            print(json.dumps({"info": asdict(dev.info), "state": _serialize(state)}, indent=2))
    finally:
        await client.close()
    return 0


def _serialize(state) -> dict[str, object]:
    d = asdict(state)
    if d.get("last_update"):
        d["last_update"] = state.last_update.isoformat()
    d["mode"] = state.mode.value
    return d


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--username", required=True)
    parser.add_argument("--region", default="us", choices=["us", "eu"])
    parser.add_argument("--password", default=None, help="(optional; prompted if omitted)")
    args = parser.parse_args()
    password = args.password or getpass.getpass("Blueair password: ")
    return asyncio.run(_run(args.username, password, args.region))


if __name__ == "__main__":
    sys.exit(main())
