"""Config flow."""

from __future__ import annotations

import re
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import (
    CONF_EMAIL,
    CONF_LATITUDE,
    CONF_LOCATION,
    CONF_LONGITUDE,
    CONF_NAME,
    CONF_RADIUS,
)
from homeassistant.helpers.selector import (
    LocationSelector,
    LocationSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import DEFAULT_RADIUS, DOMAIN, MAX_RADIUS, MIN_RADIUS

# Strict on purpose: the address is sent in a request header.
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")


class PlanningConfigFlow(ConfigFlow, domain=DOMAIN):
    """Pick a place and a distance."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the details."""
        errors: dict[str, str] = {}
        if user_input is not None:
            place = user_input[CONF_LOCATION]
            radius = place.get(CONF_RADIUS, DEFAULT_RADIUS)
            email = user_input[CONF_EMAIL].strip()
            if not EMAIL.fullmatch(email):
                errors[CONF_EMAIL] = "invalid_email"
            if not (48 < place[CONF_LATITUDE] < 62 and -11 < place[CONF_LONGITUDE] < 4):
                errors[CONF_LOCATION] = "outside_uk"
            elif not MIN_RADIUS <= radius <= MAX_RADIUS:
                errors[CONF_LOCATION] = "invalid_radius"
            if not errors:
                location = {
                    CONF_LATITUDE: place[CONF_LATITUDE],
                    CONF_LONGITUDE: place[CONF_LONGITUDE],
                    CONF_RADIUS: radius,
                }
                self._async_abort_entries_match({CONF_LOCATION: location})
                return self.async_create_entry(
                    title=user_input[CONF_NAME].strip() or "Home",
                    data={CONF_EMAIL: email, CONF_LOCATION: location},
                )

        entries = self._async_current_entries()
        defaults = {
            CONF_NAME: self.hass.config.location_name,
            CONF_LOCATION: {
                CONF_LATITUDE: self.hass.config.latitude,
                CONF_LONGITUDE: self.hass.config.longitude,
                CONF_RADIUS: DEFAULT_RADIUS,
            },
        }
        if entries:
            defaults[CONF_EMAIL] = entries[0].data[CONF_EMAIL]
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_NAME): TextSelector(),
                        vol.Required(CONF_LOCATION): LocationSelector(
                            LocationSelectorConfig(radius=True)
                        ),
                        vol.Required(CONF_EMAIL): TextSelector(
                            TextSelectorConfig(type=TextSelectorType.EMAIL)
                        ),
                    }
                ),
                user_input or defaults,
            ),
            errors=errors,
        )
