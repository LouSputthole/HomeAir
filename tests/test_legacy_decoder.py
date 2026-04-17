import json
from pathlib import Path

from custom_components.homeair.api.legacy import _state_from_legacy
from custom_components.homeair.api.models import FanMode

FIX = Path(__file__).parent / "fixtures"


def test_decodes_pure_211_state() -> None:
    attrs = json.loads((FIX / "legacy_attrs_pure_211.json").read_text())
    data = json.loads((FIX / "legacy_datapoints_pure_211.json").read_text())

    state = _state_from_legacy("uuid-1", attrs, data)

    assert state.power is True
    assert state.fan_speed == 2
    assert state.mode is FanMode.MANUAL
    assert state.led_brightness == 3
    assert state.child_lock is False
    assert state.night_mode is False
    assert state.filter_life_pct == 88
    assert state.sensors.pm2_5 == 7
    assert state.sensors.pm10 == 11
    assert state.sensors.temperature_c == 22.1
    assert state.sensors.humidity_pct == 39
    assert state.sensors.co2 == 620
    assert state.sensors.voc == 180


def test_fan_speed_zero_means_off() -> None:
    attrs = [{"name": "fan_speed", "currentValue": "0"}]
    state = _state_from_legacy("u", attrs, {})
    assert state.power is False
    assert state.fan_speed == 0
