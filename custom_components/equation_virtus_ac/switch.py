"""Switch platform for Equation Virtus AC modes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EquationVirtusConfigEntry
from .api import EnkiDevice, parse_boolean_mode
from .const import DOMAIN
from .coordinator import EquationVirtusCoordinator


@dataclass(frozen=True, kw_only=True)
class EquationVirtusSwitchDescription(SwitchEntityDescription):
    """Description for an Equation Virtus switch."""

    field_name: str


SWITCH_DESCRIPTIONS: tuple[EquationVirtusSwitchDescription, ...] = (
    EquationVirtusSwitchDescription(
        key="sleep_mode",
        translation_key="sleep",
        field_name="sleepMode",
        icon="mdi:power-sleep",
    ),
    EquationVirtusSwitchDescription(
        key="quiet_mode",
        translation_key="quiet",
        field_name="quietMode",
        icon="mdi:volume-low",
    ),
    EquationVirtusSwitchDescription(
        key="health_mode",
        translation_key="health",
        field_name="healthMode",
        icon="mdi:air-filter",
    ),
    EquationVirtusSwitchDescription(
        key="self_clean_mode",
        translation_key="self_clean",
        field_name="selfCleanMode",
        icon="mdi:shimmer",
    ),
    EquationVirtusSwitchDescription(
        key="frost_protection_mode",
        translation_key="frost_protection",
        field_name="frostProtectionMode",
        icon="mdi:snowflake-thermometer",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EquationVirtusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up mode switch entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EquationVirtusModeSwitch(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in SWITCH_DESCRIPTIONS
    )


class EquationVirtusModeSwitch(
    CoordinatorEntity[EquationVirtusCoordinator], SwitchEntity
):
    """Switch for one boolean Equation Virtus AC mode."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: EquationVirtusCoordinator,
        device_id: str,
        description: EquationVirtusSwitchDescription,
    ) -> None:
        """Initialize switch."""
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
    def is_on(self) -> bool | None:
        """Return whether the mode is enabled."""
        return parse_boolean_mode(
            self._device,
            self.entity_description.field_name,
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the mode on."""
        await self.coordinator.api.set_boolean_mode(
            self._device,
            self.entity_description.field_name,
            True,
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the mode off."""
        await self.coordinator.api.set_boolean_mode(
            self._device,
            self.entity_description.field_name,
            False,
        )
        await self.coordinator.async_request_refresh()
