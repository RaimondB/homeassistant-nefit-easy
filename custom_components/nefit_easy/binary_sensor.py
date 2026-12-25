"""Binary sensor platform for Nefit/Bosch Easy.

From raw ``uiStatus`` codes: HMD (holiday) and ESI (powersave), each
"on"/"off", and BAI (what the boiler is doing now; HW = hot water).
``DHW`` is the hot-water supply *setting*, not activity: see switch.py.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .boiler_codes import is_fault
from .const import DOMAIN
from .coordinator import NefitDataUpdateCoordinator
from .entity import NefitEntity


@dataclass(frozen=True, kw_only=True)
class NefitBinaryDescription(BinarySensorEntityDescription):
    """Binary sensor description with an is_on extractor."""

    is_on_fn: Callable[[dict[str, Any]], bool | None]


# The device is inconsistent: HMD/FPA/ESI/DHW use "on"/"off" while
# BBE/BLE/BMR use "true"/"false" (verified against a real device — the
# reference nefit-easy-commands parseBoolean only handles on/off and
# returns null for these, which is a latent bug we don't reproduce).
_TRUE = {"on", "true", "1", "yes"}
_FALSE = {"off", "false", "0", "no"}


def _flag(code: str) -> Callable[[dict[str, Any]], bool | None]:
    def _fn(data: dict[str, Any]) -> bool | None:
        val = str(data.get("uiStatus", {}).get(code, "")).lower()
        if val in _TRUE:
            return True
        if val in _FALSE:
            return False
        return None

    return _fn


def _heating_water(data: dict[str, Any]) -> bool | None:
    """Whether the boiler is heating water now (BAI: No / CH / HW)."""
    indicator = data.get("uiStatus", {}).get("BAI")
    return {"HW": True, "CH": False, "No": False}.get(indicator)


BINARY_SENSORS: tuple[NefitBinaryDescription, ...] = (
    NefitBinaryDescription(
        key="holiday_mode",
        translation_key="holiday_mode",
        is_on_fn=_flag("HMD"),
    ),
    NefitBinaryDescription(
        key="powersave_mode",
        translation_key="powersave_mode",
        device_class=BinarySensorDeviceClass.POWER,
        is_on_fn=_flag("ESI"),
    ),
    NefitBinaryDescription(
        key="hot_water_active",
        translation_key="hot_water_active",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=_heating_water,
    ),
    NefitBinaryDescription(
        key="boiler_problem",
        translation_key="boiler_problem",
        device_class=BinarySensorDeviceClass.PROBLEM,
        is_on_fn=lambda d: is_fault(d.get("displayCode"), d.get("causeCode")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: NefitDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(NefitBinarySensor(coordinator, desc) for desc in BINARY_SENSORS)


class NefitBinarySensor(NefitEntity, BinarySensorEntity):
    """A single Nefit-derived binary sensor."""

    entity_description: NefitBinaryDescription

    def __init__(
        self,
        coordinator: NefitDataUpdateCoordinator,
        description: NefitBinaryDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{self._serial}_{description.key}"

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.is_on_fn(self.coordinator.data or {})
