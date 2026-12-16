"""Config flow: only the tracker topic prefix. The broker connection is Home Assistant's MQTT integration."""
from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import CONF_TOPIC_PREFIX, DEFAULT_TOPIC_PREFIX, DOMAIN
from .protocol import normalize_prefix


class PtzTrackerConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if not self.hass.config_entries.async_entries("mqtt"):
            return self.async_abort(reason="mqtt_required")
        if user_input is not None:
            try:
                prefix = normalize_prefix(user_input[CONF_TOPIC_PREFIX])
            except ValueError:
                errors[CONF_TOPIC_PREFIX] = "invalid_prefix"
            else:
                await self.async_set_unique_id(prefix)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=f"PTZ tracker ({prefix})", data={CONF_TOPIC_PREFIX: prefix})
        return self.async_show_form(
            step_id="user", errors=errors,
            data_schema=vol.Schema({vol.Required(CONF_TOPIC_PREFIX, default=DEFAULT_TOPIC_PREFIX): str}))
