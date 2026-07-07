"""Sensor platform for Equation Virtus AC diagnostics."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EquationVirtusConfigEntry
from .api import (
    EnkiDevice,
    parse_fan_speed,
    parse_horizontal_swing,
    parse_operating_mode,
    parse_power,
    parse_target_temperature,
    parse_temperature,
    parse_vertical_swing,
)
from .const import DOMAIN
from .coordinator import EquationVirtusCoordinator


@dataclass(frozen=True, kw_only=True)
class EquationVirtusSensorDescription(SensorEntityDescription):
    """Description for an Equation Virtus sensor."""

    value_fn: Callable[[EnkiDevice], Any]


SENSOR_DESCRIPTIONS: tuple[EquationVirtusSensorDescription, ...] = (
    EquationVirtusSensorDescription(
        key="current_temperature",
        translation_key="current_temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        value_fn=parse_temperature,
    ),
    EquationVirtusSensorDescription(
        key="target_temperature",
        translation_key="target_temperature",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        value_fn=parse_target_temperature,
    ),
    EquationVirtusSensorDescription(
        key="power_state",
        translation_key="power_state",
        icon="mdi:power",
        value_fn=lambda device: _format_power(parse_power(device)),
    ),
    EquationVirtusSensorDescription(
        key="operating_mode",
        translation_key="operating_mode",
        icon="mdi:air-conditioner",
        value_fn=lambda device: _format_operating_mode(parse_operating_mode(device)),
    ),
    EquationVirtusSensorDescription(
        key="fan_speed",
        translation_key="fan_speed",
        icon="mdi:fan",
        value_fn=lambda device: _format_fan_speed(parse_fan_speed(device)),
    ),
    EquationVirtusSensorDescription(
        key="horizontal_swing",
        translation_key="horizontal_orientation",
        icon="mdi:arrow-left-right",
        value_fn=lambda device: _format_horizontal_swing(parse_horizontal_swing(device)),
    ),
    EquationVirtusSensorDescription(
        key="vertical_swing",
        translation_key="vertical_orientation",
        icon="mdi:arrow-up-down",
        value_fn=lambda device: _format_vertical_swing(parse_vertical_swing(device)),
    ),
)


def _format_power(value: bool | None) -> str | None:
    """Format power state as a stable sensor value."""
    if value is None:
        return None
    return "on" if value else "off"


def _format_operating_mode(value: str | None) -> str | None:
    """Map Enki operating mode to translation-friendly state."""
    if value is None:
        return None
    return {
        "COOL": "cool",
        "HEAT": "heat",
        "DRY": "dry",
        "FAN": "fan_only",
        "FAN_ONLY": "fan_only",
        "AUTO": "auto",
    }.get(value)


def _format_fan_speed(value: str | None) -> str | None:
    """Map Enki fan speed to translation-friendly state."""
    if value is None:
        return None
    return {
        "LOW": "low",
        "MEDIUM": "medium",
        "HIGH": "high",
        "AUTO": "auto",
    }.get(value)


def _format_vertical_swing(value: str | None) -> str | None:
    """Map Enki vertical swing to translation-friendly state."""
    if value is None:
        return None
    return {
        "AUTO": "auto",
        "NIV_1": "very_low",
        "NIV_2": "low",
        "NIV_3": "high",
        "NIV_4": "very_high",
    }.get(value)


def _format_horizontal_swing(value: str | None) -> str | None:
    """Map Enki horizontal swing to translation-friendly state."""
    if value is None:
        return None
    return {
        "AUTO": "auto",
        "NIV_1": "center",
        "NIV_2": "far_left",
        "NIV_3": "left",
        "NIV_4": "right",
        "NIV_5": "far_right",
    }.get(value)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EquationVirtusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up diagnostic sensor entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EquationVirtusSensor(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in SENSOR_DESCRIPTIONS
    )


class EquationVirtusSensor(
    CoordinatorEntity[EquationVirtusCoordinator], SensorEntity
):
    """Sensor for one Equation Virtus AC value."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EquationVirtusCoordinator,
        device_id: str,
        description: EquationVirtusSensorDescription,
    ) -> None:
        """Initialize sensor."""
        super().__init__(coordinator)
        self._device_id = device_id
        self.entity_description = description
        self._attr_unique_id = f"{self._device.unique_id}_{description.key}"

    @property
    def _device(self) -> EnkiDevice:
        """Return current device data."""
        return self.coordinator.data[self._device_id]

    @property
    def device_info(self) -> dict[str, Any]:
        """Return device info."""
        device = self._device
        return {
            "identifiers": {(DOMAIN, device.unique_id)},
            "name": device.name,
            "manufacturer": device.data.get("manufacturerId", "Equation"),
            "model": device.data.get("modelNumber", "AD-WMACKC-U1"),
            "sw_version": device.data.get("version"),
        }

    @property
    def native_value(self) -> Any:
        """Return sensor value."""
        return self.entity_description.value_fn(self._device)
