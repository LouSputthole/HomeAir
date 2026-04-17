import json
from pathlib import Path

from custom_components.homeair.api.aws import _state_from_shadow
from custom_components.homeair.api.models import FanMode

FIX = Path(__file__).parent / "fixtures"


def test_decodes_211i_max_shadow() -> None:
    shadow = json.loads((FIX / "aws_shadow_211i_max.json").read_text())
    state = _state_from_shadow("dev-1", shadow)

    assert state.online is True
    assert state.power is True
    assert state.fan_speed == 2
    assert state.mode is FanMode.MANUAL
    assert state.led_brightness == 3
    assert state.sensors.pm2_5 == 6
    assert state.sensors.pm10 == 8
    assert state.sensors.temperature_c == 22.4
    assert state.sensors.humidity_pct == 41
    assert state.sensors.wifi_rssi == -52


def test_standby_maps_to_power_off() -> None:
    state = _state_from_shadow(
        "dev-1", {"state": {"reported": {"standby": True, "fanspeed": 0}}}
    )
    assert state.power is False
    assert state.fan_speed == 0


def test_automode_maps_to_auto_preset() -> None:
    state = _state_from_shadow(
        "dev-1", {"state": {"reported": {"automode": True, "fanspeed": 2}}}
    )
    assert state.mode is FanMode.AUTO
