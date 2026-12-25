"""Binary sensor mapping: uiStatus flags + boiler problem from code."""

from __future__ import annotations

import pytest
from homeassistant.components.binary_sensor import BinarySensorDeviceClass

from custom_components.nefit_easy.binary_sensor import BINARY_SENSORS

_BY_KEY = {d.key: d for d in BINARY_SENSORS}
_FLAG = {
    "holiday_mode": "HMD",
    "powersave_mode": "ESI",
}


def test_entities() -> None:
    assert set(_BY_KEY) == {*_FLAG, "hot_water_active", "boiler_problem"}
    assert "boiler_block" not in _BY_KEY
    assert _BY_KEY["boiler_problem"].device_class is BinarySensorDeviceClass.PROBLEM


@pytest.mark.parametrize("key", list(_FLAG))
@pytest.mark.parametrize(
    ("raw", "expected"),
    [("on", True), ("off", False), ("true", True), ("false", False), ("?", None)],
)
def test_flag_mapping(key, raw, expected) -> None:
    desc = _BY_KEY[key]
    assert desc.is_on_fn({"uiStatus": {_FLAG[key]: raw}}) is expected


@pytest.mark.parametrize(
    ("display_code", "expected"),
    [
        ("-H", False),
        ("=H", False),
        ("2E", True),
        ("6A", True),
        ("ZZ", None),
        (None, None),
    ],
)
def test_boiler_problem(display_code, expected) -> None:
    is_on = _BY_KEY["boiler_problem"].is_on_fn({"displayCode": display_code})
    assert is_on is expected


def test_boiler_problem_uses_cause_code() -> None:
    fn = _BY_KEY["boiler_problem"].is_on_fn
    assert fn({"displayCode": "0H", "causeCode": 0}) is False
    # Nefit TrendLine (EMS2) standby: state in the cause code, not a fault
    # (issue #62).
    assert fn({"displayCode": "0H", "causeCode": 203}) is False
    assert fn({"displayCode": "2E", "causeCode": 207}) is True
    assert fn({"displayCode": "ZZ", "causeCode": 7}) is True


@pytest.mark.parametrize(
    ("ui_status", "expected"),
    [
        ({"BAI": "HW", "DHW": "on"}, True),  # heating water
        ({"BAI": "No", "DHW": "on"}, False),  # only enabled (issue #59)
        ({"BAI": "CH", "DHW": "on"}, False),  # heating the house
        ({"DHW": "on"}, None),  # no indicator: unknown, not "on"
        ({"BAI": "??"}, None),
    ],
)
def test_hot_water_active_is_activity_not_the_setting(ui_status, expected) -> None:
    is_on = _BY_KEY["hot_water_active"].is_on_fn
    assert is_on({"uiStatus": ui_status}) is expected
