"""Config flow for Equation Virtus AC."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EnkiApi, EnkiAuthError, EnkiApiError
from .const import CONF_PASSWORD, CONF_USERNAME, DOMAIN


STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)


async def _validate_input(
    hass: HomeAssistant, user_input: dict[str, Any]
) -> tuple[str, int]:
    """Validate credentials and return account title plus discovered AC count."""
    api = EnkiApi(
        hass,
        user_input[CONF_USERNAME],
        user_input[CONF_PASSWORD],
        session=async_get_clientsession(hass),
    )
    await api.connect()
    devices = await api.get_air_conditioners()
    return user_input[CONF_USERNAME], len(devices)


class EquationVirtusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Equation Virtus AC."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                title, count = await _validate_input(self.hass, user_input)
            except EnkiAuthError:
                errors["base"] = "invalid_auth"
            except EnkiApiError:
                errors["base"] = "cannot_connect"
            except Exception:
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(title.lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Equation Virtus AC ({count})",
                    data={
                        CONF_USERNAME: user_input[CONF_USERNAME],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

