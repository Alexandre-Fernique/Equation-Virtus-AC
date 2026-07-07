"""Climate platform for Equation Virtus AC."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature
from homeassistant.components.climate.const import (
    FAN_AUTO,
    FAN_HIGH,
    FAN_LOW,
    FAN_MEDIUM,
    HVACMode,
)
from homeassistant.const import ATTR_TEMPERATURE, UnitOfTemperature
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
from .const import DOMAIN, LOGGER
from .coordinator import EquationVirtusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EquationVirtusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up climate entities."""
    coordinator = entry.runtime_data.coordinator
    entities = [
        EquationVirtusClimate(coordinator, device_id)
        for device_id in coordinator.data
    ]
    LOGGER.debug(
        "Adding %s Equation Virtus climate entities: %s",
        len(entities),
        [entity.unique_id for entity in entities],
    )
    async_add_entities(entities)


class EquationVirtusClimate(
    CoordinatorEntity[EquationVirtusCoordinator], ClimateEntity
):
    """Equation Virtus AC climate entity."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_translation_key = "ac"
    _attr_entity_registry_enabled_default = True
    _attr_available = True
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_min_temp = 16
    _attr_max_temp = 30
    _attr_target_temperature_step = 1
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.SWING_HORIZONTAL_MODE
    )
    _attr_hvac_modes = [
        HVACMode.OFF,
        HVACMode.COOL,
        HVACMode.HEAT,
        HVACMode.DRY,
        HVACMode.FAN_ONLY,
        HVACMode.AUTO,
    ]
    _attr_fan_modes = [FAN_LOW, FAN_MEDIUM, FAN_HIGH, FAN_AUTO]
    _attr_swing_modes = ["auto", "very_low", "low", "high", "very_high"]
    _attr_swing_horizontal_modes = [
        "auto",
        "far_left",
        "left",
        "center",
        "right",
        "far_right",
    ]

    _hvac_to_enki = {
        HVACMode.COOL: "COOL",
        HVACMode.HEAT: "HEAT",
        HVACMode.DRY: "DRY",
        HVACMode.FAN_ONLY: "FAN",
        HVACMode.AUTO: "AUTO",
    }
    _enki_to_hvac = {
        "COOL": HVACMode.COOL,
        "HEAT": HVACMode.HEAT,
        "DRY": HVACMode.DRY,
        "FAN": HVACMode.FAN_ONLY,
        "FAN_ONLY": HVACMode.FAN_ONLY,
        "AUTO": HVACMode.AUTO,
    }
    _enki_to_ha_fan_mode = {
        "LOW": FAN_LOW,
        "MEDIUM": FAN_MEDIUM,
        "HIGH": FAN_HIGH,
        "AUTO": FAN_AUTO,
    }
    _ha_to_enki_fan_mode = {
        FAN_LOW: "LOW",
        FAN_MEDIUM: "MEDIUM",
        FAN_HIGH: "HIGH",
        FAN_AUTO: "AUTO",
    }
    _enki_to_ha_vertical_swing_mode = {
        "AUTO": "auto",
        "NIV_1": "very_high",
        "NIV_2": "high",
        "NIV_3": "low",
        "NIV_4": "very_low",
    }
    _ha_to_enki_vertical_swing_mode = {
        "auto": "AUTO",
        "very_high": "NIV_1",
        "high": "NIV_2",
        "low": "NIV_3",
        "very_low": "NIV_4",
    }
    _enki_to_ha_horizontal_swing_mode = {
        "AUTO": "auto",
        "NIV_1": "center",
        "NIV_2": "far_left",
        "NIV_3": "left",
        "NIV_4": "right",
        "NIV_5": "far_right",
    }
    _ha_to_enki_horizontal_swing_mode = {
        "auto": "AUTO",
        "center": "NIV_1",
        "far_left": "NIV_2",
        "left": "NIV_3",
        "right": "NIV_4",
        "far_right": "NIV_5",
    }
    _HORIZONTAL_OPTION_ICONS = {
        "far_left": "mdi:chevron-double-left",
        "left": "mdi:chevron-left",
        "center": "mdi:circle-small",
        "right": "mdi:chevron-right",
        "far_right": "mdi:chevron-double-right",
    }
    _VERTICAL_OPTION_ICONS = {
        "very_high": "mdi:chevron-double-up",
        "high": "mdi:chevron-up",
        "low": "mdi:chevron-down",
        "very_low": "mdi:chevron-double-down",
    }

    def __init__(
        self, coordinator: EquationVirtusCoordinator, device_id: str
    ) -> None:
        """Initialize entity."""
        super().__init__(coordinator)
        self._device_id = device_id
        device = self._device
        self._attr_unique_id = f"{device.unique_id}_climate"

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
    def available(self) -> bool:
        """Return whether entity is available."""
        return True

    @property
    def assumed_state(self) -> bool:
        """Return whether the state is assumed."""
        return not bool(self._device.ac_state)

    @property
    def hvac_mode(self) -> HVACMode:
        """Return current HVAC mode."""
        is_on = parse_power(self._device)
        if not is_on:
            return HVACMode.OFF
        operating_mode = parse_operating_mode(self._device)
        return self._enki_to_hvac.get(operating_mode or "", HVACMode.COOL)

    @property
    def current_temperature(self) -> float | None:
        """Return current temperature."""
        return parse_temperature(self._device)

    @property
    def target_temperature(self) -> float | None:
        """Return target temperature."""
        return parse_target_temperature(self._device) or 24

    @property
    def fan_mode(self) -> str | None:
        """Return fan mode."""
        raw_mode = parse_fan_speed(self._device)
        if raw_mode is None:
            return None
        return self._enki_to_ha_fan_mode.get(raw_mode)

    @property
    def swing_mode(self) -> str | None:
        """Return vertical swing mode."""
        raw_mode = parse_vertical_swing(self._device)
        if raw_mode is None:
            return None
        return self._enki_to_ha_vertical_swing_mode.get(raw_mode)

    @property
    def swing_horizontal_mode(self) -> str | None:
        """Return horizontal swing mode."""
        raw_mode = parse_horizontal_swing(self._device)
        if raw_mode is None:
            return None
        return self._enki_to_ha_horizontal_swing_mode.get(raw_mode)

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Expose orientation icons for dashboards/templates."""
        attrs: dict[str, str] = {}

        if self.swing_mode == "auto":
            attrs["swing_mode_icon"] = "mdi:autorenew"
        elif self.swing_mode is not None:
            attrs["swing_mode_icon"] = self._VERTICAL_OPTION_ICONS.get(
                self.swing_mode,
                "mdi:arrow-up-down",
            )

        if self.swing_horizontal_mode == "auto":
            attrs["swing_horizontal_mode_icon"] = "mdi:autorenew"
        elif self.swing_horizontal_mode is not None:
            attrs["swing_horizontal_mode_icon"] = self._HORIZONTAL_OPTION_ICONS.get(
                self.swing_horizontal_mode,
                "mdi:arrow-left-right",
            )

        return attrs

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Set HVAC mode."""
        if hvac_mode not in self.hvac_modes:
            raise ValueError(f"Unsupported HVAC mode: {hvac_mode}")
        try:
            if hvac_mode == HVACMode.OFF:
                await self.coordinator.api.set_power(self._device, False)
            else:
                await self.coordinator.api.set_operating_mode(
                    self._device,
                    self._hvac_to_enki[hvac_mode],
                )
                await self.coordinator.api.set_power(self._device, True)
        except Exception:
            LOGGER.exception("Failed to set Equation Virtus AC HVAC mode")
            raise
        await self.coordinator.async_request_refresh()

    async def async_turn_on(self) -> None:
        """Turn the AC on."""
        await self.async_set_hvac_mode(HVACMode.COOL)

    async def async_turn_off(self) -> None:
        """Turn the AC off."""
        await self.async_set_hvac_mode(HVACMode.OFF)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set target temperature."""
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        try:
            await self.coordinator.api.set_temperature(self._device, float(temperature))
        except Exception:
            LOGGER.exception("Failed to set Equation Virtus AC temperature")
            raise
        await self.coordinator.async_request_refresh()

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        """Set fan mode."""
        if fan_mode not in self.fan_modes:
            raise ValueError(f"Unsupported fan mode: {fan_mode}")
        enki_fan_mode = self._ha_to_enki_fan_mode[fan_mode]
        try:
            await self.coordinator.api.set_fan_speed(self._device, enki_fan_mode)
        except Exception:
            LOGGER.exception("Failed to set Equation Virtus AC fan mode")
            raise
        await self.coordinator.async_request_refresh()

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        """Set vertical swing mode."""
        if swing_mode not in self.swing_modes:
            raise ValueError(f"Unsupported swing mode: {swing_mode}")
        enki_swing_mode = self._ha_to_enki_vertical_swing_mode[swing_mode]
        try:
            await self.coordinator.api.set_vertical_swing(self._device, enki_swing_mode)
        except Exception:
            LOGGER.exception("Failed to set Equation Virtus AC swing mode")
            raise
        await self.coordinator.async_request_refresh()

    async def async_set_swing_horizontal_mode(
        self, swing_horizontal_mode: str
    ) -> None:
        """Set horizontal swing mode."""
        if swing_horizontal_mode not in self.swing_horizontal_modes:
            raise ValueError(
                f"Unsupported horizontal swing mode: {swing_horizontal_mode}"
            )
        enki_horizontal_swing_mode = self._ha_to_enki_horizontal_swing_mode[
            swing_horizontal_mode
        ]
        try:
            await self.coordinator.api.set_horizontal_swing(
                self._device,
                enki_horizontal_swing_mode,
            )
        except Exception:
            LOGGER.exception(
                "Failed to set Equation Virtus AC horizontal swing mode"
            )
            raise
        await self.coordinator.async_request_refresh()
