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

@dataclass(frozen=True, kw_only=True)
class EquationVirtusSelectDescription(SelectEntityDescription):
    """Description for an Equation Virtus select."""

    axis: str
    options: tuple[str, ...]
    from_enki: dict[str, str]
    to_enki: dict[str, str]
    value_fn: Callable[[EnkiDevice], str | None]


SELECT_DESCRIPTIONS: tuple[EquationVirtusSelectDescription, ...] = (
    EquationVirtusSelectDescription(
        key="horizontal_orientation",
        translation_key="horizontal_orientation",
        icon="mdi:arrow-left-right",
        axis="horizontal",
        options=(
            "auto",
            "far_left",
            "left",
            "center",
            "right",
            "far_right",
        ),
        from_enki={
            "AUTO": "auto",
            "NIV_2": "far_left",
            "NIV_3": "left",
            "NIV_1": "center",
            "NIV_4": "right",
            "NIV_5": "far_right",
        },
        to_enki={
            "auto": "AUTO",
            "far_left": "NIV_2",
            "left": "NIV_3",
            "center": "NIV_1",
            "right": "NIV_4",
            "far_right": "NIV_5",
        },
        value_fn=parse_horizontal_swing,
    ),
    EquationVirtusSelectDescription(
        key="vertical_orientation",
        translation_key="vertical_orientation",
        icon="mdi:arrow-up-down",
        axis="vertical",
        options=("auto", "very_high", "high", "low", "very_low"),
        from_enki={
            "AUTO": "auto",
            "NIV_1": "very_high",
            "NIV_2": "high",
            "NIV_3": "low",
            "NIV_4": "very_low",
        },
        to_enki={
            "auto": "AUTO",
            "very_high": "NIV_1",
            "high": "NIV_2",
            "low": "NIV_3",
            "very_low": "NIV_4",
        },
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
        self,
        coordinator: EquationVirtusCoordinator,
        device_id: str,
        description: EquationVirtusSelectDescription,
    ) -> None:
        """Initialize select."""
        super().__init__(coordinator)
        self._device_id = device_id
        self.entity_description = description
        self._attr_options = list(description.options)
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
        raw_value = self.entity_description.value_fn(self._device)
        if raw_value is None:
            return None
        return self.entity_description.from_enki.get(raw_value)

    @property
    def icon(self) -> str | None:
        """Return an icon matching the currently selected orientation."""
        option = self.current_option
        if option == "auto":
            return "mdi:autorenew"
        if self.entity_description.axis == "horizontal":
            return self._HORIZONTAL_OPTION_ICONS.get(
                option,
                self.entity_description.icon,
            )
        return self._VERTICAL_OPTION_ICONS.get(
            option,
            self.entity_description.icon,
        )

    async def async_select_option(self, option: str) -> None:
        """Set selected orientation."""
        if option not in self.options:
            raise ValueError(f"Unsupported orientation: {option}")
        enki_value = self.entity_description.to_enki[option]
        await self.coordinator.api.set_swing_orientation(
            self._device,
            self.entity_description.axis,
            enki_value,
        )
        await self.coordinator.async_request_refresh()
