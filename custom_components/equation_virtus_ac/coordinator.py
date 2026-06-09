"""Coordinator for Equation Virtus AC."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .api import EnkiApi, EnkiDevice
from .const import DOMAIN, LOGGER, SCAN_INTERVAL_SECONDS


class EquationVirtusCoordinator(DataUpdateCoordinator[dict[str, EnkiDevice]]):
    """Fetch Enki AC devices."""

    def __init__(self, hass: HomeAssistant, api: EnkiApi, entry: ConfigEntry) -> None:
        """Initialize coordinator."""
        super().__init__(
            hass,
            LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
        )
        self.api = api

    async def _async_update_data(self) -> dict[str, EnkiDevice]:
        """Fetch data from API."""
        devices = await self.api.get_air_conditioners()
        return {device.unique_id: device for device in devices}

