"""Select platform for Equation Virtus AC orientation controls."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import EquationVirtusConfigEntry
from .api import EnkiDevice, parse_horizontal_swing, parse_vertical_swing
from .const import DOMAIN
from .coordinator import EquationVirtusCoordinator

ORIENTATION_OPTIONS = ["NIV_1", "NIV_2", "NIV_3", "NIV_4", "NIV_5"]


@dataclass(frozen=True, kw_only=True)
class EquationVirtusSelectDescription(SelectEntityDescription):
    """Description for an Equation Virtus select."""

    axis: str
    value_fn: Callable[[EnkiDevice], str | None]


SELECT_DESCRIPTIONS: tuple[EquationVirtusSelectDescription, ...] = (
    EquationVirtusSelectDescription(
        key="horizontal_orientation",
        translation_key="horizontal_orientation",
        icon="mdi:arrow-left-right",
        axis="horizontal",
        value_fn=parse_horizontal_swing,
    ),
    EquationVirtusSelectDescription(
        key="vertical_orientation",
        translation_key="vertical_orientation",
        icon="mdi:arrow-up-down",
        axis="vertical",
        value_fn=parse_vertical_swing,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: EquationVirtusConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up orientation select entities."""
    coordinator = entry.runtime_data.coordinator
    async_add_entities(
        EquationVirtusOrientationSelect(coordinator, device_id, description)
        for device_id in coordinator.data
        for description in SELECT_DESCRIPTIONS
    )


class EquationVirtusOrientationSelect(
    CoordinatorEntity[EquationVirtusCoordinator], SelectEntity
):
    """Select for one Equation Virtus AC orientation axis."""

    _attr_has_entity_name = True
    _attr_options = ORIENTATION_OPTIONS

    def __init__(
        self,
        coordinator: EquationVirtusCoordinator,
        device_id: str,
        description: EquationVirtusSelectDescription,
    ) -> None:
        """Initialize select."""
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
    def current_option(self) -> str | None:
        """Return selected orientation."""
        return self.entity_description.value_fn(self._device)

    async def async_select_option(self, option: str) -> None:
        """Set selected orientation."""
        if option not in self.options:
            raise ValueError(f"Unsupported orientation: {option}")
        await self.coordinator.api.set_swing_orientation(
            self._device,
            self.entity_description.axis,
            option,
        )
        await self.coordinator.async_request_refresh()
