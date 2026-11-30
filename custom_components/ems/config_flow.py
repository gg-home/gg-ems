"""Initial single-instance setup flow; external configuration is deferred."""

import voluptuous as vol

from homeassistant import config_entries

from .const import DOMAIN


class EmsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Require explicit acknowledgement of the historical-data migration."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        errors = {}
        if user_input is not None:
            if user_input.get("migration_ready"):
                return self.async_create_entry(title="EMS", data={})
            errors["base"] = "migration_required"
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required("migration_ready", default=False): bool}),
            errors=errors,
        )
