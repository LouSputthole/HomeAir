from custom_components.homeair.api.models import DeviceState, FanMode, SensorReading


def test_merge_preserves_sticky_values() -> None:
    base = DeviceState(
        device_id="x",
        online=True,
        power=True,
        fan_speed=2,
        mode=FanMode.MANUAL,
        sensors=SensorReading(pm2_5=10, temperature_c=22),
    )
    delta = DeviceState(
        device_id="x",
        online=True,
        fan_speed=0,  # default-ish; merge should keep previous 2
        sensors=SensorReading(pm2_5=5),  # partial update
    )
    merged = base.merge(delta)
    assert merged.fan_speed == 2
    assert merged.sensors.pm2_5 == 5
    assert merged.sensors.temperature_c == 22
