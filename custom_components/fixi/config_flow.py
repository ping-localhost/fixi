"""Config flow for Fixi."""

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_COUNT, CONF_LATITUDE, CONF_LONGITUDE, CONF_RADIUS
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN


def _config_schema() -> vol.Schema:
    """Return the configuration form schema."""
    return vol.Schema(
        {
            vol.Required(CONF_LATITUDE): vol.All(
                vol.Coerce(float),
                vol.Range(min=-90, max=90),
            ),
            vol.Required(CONF_LONGITUDE): vol.All(
                vol.Coerce(float),
                vol.Range(min=-180, max=180),
            ),
            vol.Required(CONF_RADIUS): vol.All(
                vol.Coerce(float),
                vol.Range(min=0),
            ),
            vol.Required(CONF_COUNT): cv.positive_int,
        }
    )


class FixiConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure Fixi from the Home Assistant UI."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        _config_entry: config_entries.ConfigEntry,
    ) -> "FixiOptionsFlow":
        """Create the options flow."""
        return FixiOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Create a Fixi config entry."""
        if user_input is not None:
            await self.async_set_unique_id(DOMAIN)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title="Fixi", data=user_input)

        schema = self.add_suggested_values_to_schema(
            _config_schema(),
            {
                CONF_LATITUDE: self.hass.config.latitude,
                CONF_LONGITUDE: self.hass.config.longitude,
                CONF_RADIUS: 1000,
                CONF_COUNT: 50,
            },
        )
        return self.async_show_form(step_id="user", data_schema=schema)


class FixiOptionsFlow(config_entries.OptionsFlowWithReload):
    """Manage Fixi location and report settings."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Update Fixi settings."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                _config_schema(),
                {**self.config_entry.data, **self.config_entry.options},
            ),
        )
