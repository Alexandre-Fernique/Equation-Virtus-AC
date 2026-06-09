"""Equation Virtus AC integration."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .api import EnkiApi, EnkiApiError
from .const import CONF_PASSWORD, CONF_USERNAME, DOMAIN
from .coordinator import EquationVirtusCoordinator

PLATFORMS: list[Platform] = [
    Platform.CLIMATE,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


@dataclass
class RuntimeData:
    """Runtime data stored on the config entry."""

    api: EnkiApi
    coordinator: EquationVirtusCoordinator


type EquationVirtusConfigEntry = ConfigEntry[RuntimeData]


async def async_setup_entry(
    hass: HomeAssistant, entry: EquationVirtusConfigEntry
) -> bool:
    """Set up Equation Virtus AC from a config entry."""
    api = EnkiApi(
        hass,
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
    )
    coordinator = EquationVirtusCoordinator(hass, api, entry)

    try:
        await coordinator.async_config_entry_first_refresh()
    except EnkiApiError as err:
        raise ConfigEntryNotReady from err

    entry.runtime_data = RuntimeData(api=api, coordinator=coordinator)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: EquationVirtusConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
