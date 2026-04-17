# HomeAir

Home Assistant integration for **Blueair** air purifiers, covering both the
newer NGv2 cloud (AWS IoT — Pure 211i Max, 311i Max, 411i Max, HealthProtect
7xxx, DustMagnet 5xxx, Blue Max) **and** the legacy Classic / Sense+ REST API
(Pure 211, 211+, Classic 280i / 480i / 680i).

## Features

- Single config flow — username, password, region. Auto-detects account type.
- Fan entity: power, speed (1–3), presets `auto` / `manual` / `night`.
- Switches: child lock, night mode.
- Number: LED brightness (0–4).
- Sensors: PM1, PM2.5, PM10, VOC, tVOC, CO₂, temperature, humidity, Wi-Fi
  RSSI, filter life.
- Button: reset filter (where supported).
- Reauth flow when tokens expire.
- Options flow for poll interval (legacy devices).

## Supported devices

| Family | Models | Transport |
|---|---|---|
| NGv2 (AWS) | Pure 211i Max, 311i Max, 411i Max, HealthProtect 7xxx, DustMagnet 5xxx, Blue Max 3x50i/5x40i | Cognito + AWS IoT Shadow |
| Legacy | Pure 211, 211+, Pure 121, Classic 280i/480i/680i, Sense+ | REST over HTTPS |

## Install

### Via HACS (recommended)

1. HACS → Integrations → custom repositories → add this repo as
   **Integration**.
2. Install **HomeAir**.
3. Restart Home Assistant.
4. Settings → Devices & Services → Add Integration → **HomeAir**.

### Manual

Copy `custom_components/homeair/` into your HA `config/custom_components/`
directory and restart.

## Configuration

All configuration is done through the UI. You'll be asked for:

- **Email** — your Blueair app account.
- **Password** — your Blueair app password.
- **Region** — `US` or `EU` (choose whichever cloud your mobile app uses).

Integration options let you tune:

- **Poll interval** — 15–600 s. Default 60 s. Legacy devices only; NGv2
  shadow reads on the same cadence.

## Developer workflow

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .

# Run auth + state spike against a real account (credentials stay local):
python -m scripts.spike_aws --username you@example.com --region us
python -m scripts.spike_legacy --username you@example.com --region us

# Tests
pytest
ruff check .
```

## Architecture

```
HA entities  ──► BlueairCoordinator ──► BlueairDevice (ABC)
                                           ├── AwsBlueairDevice   (NGv2 shadow)
                                           └── LegacyBlueairDevice (REST attrs)
                                               │
                                               ▼
                                         BlueairClient (ABC)
                                         ├── AwsBlueairClient     (Cognito + /v2)
                                         └── LegacyBlueairClient  (api-*.blueair.io)
```

Both transports produce the same `DeviceState` dataclass (see
`custom_components/homeair/api/models.py`), so the HA entity layer is
transport-agnostic.

## Status

**Early alpha.** Expect schema tweaks as we record real shadow / attribute
payloads from more models. PRs welcome.

## License

Apache-2.0.
