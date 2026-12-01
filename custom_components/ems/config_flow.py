"""Single-instance EMS configuration flow."""

import voluptuous as vol

from homeassistant import config_entries

from .const import DOMAIN


class EmsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up the EMS integration."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="EMS", data={})
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({}),
        )
