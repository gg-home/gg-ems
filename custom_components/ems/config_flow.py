"""Single-instance EMS configuration flow."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import CONF_OFFPEAK_PRICE_ENTITY, CONF_PEAK_PRICE_ENTITY, DOMAIN

PRICE_ENTITY_SELECTOR = selector.EntitySelector(
    selector.EntitySelectorConfig(domain=["input_number", "sensor"])
)
PRICE_ENTITY_SCHEMA = {
    vol.Required(CONF_PEAK_PRICE_ENTITY): PRICE_ENTITY_SELECTOR,
    vol.Required(CONF_OFFPEAK_PRICE_ENTITY): PRICE_ENTITY_SELECTOR,
}


class EmsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up the EMS integration."""

    VERSION = 3

    async def async_step_user(self, user_input=None):
        """Configure the external entities that provide tariff prices."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title="EMS", data=user_input)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(PRICE_ENTITY_SCHEMA),
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry):
        """Allow tariff price entities to be changed after setup."""
        return EmsOptionsFlow()


class EmsOptionsFlow(config_entries.OptionsFlowWithReload):
    """Manage the selected peak and off-peak price entities."""

    async def async_step_init(self, user_input=None):
        """Update the tariff price entity selections."""
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        current_values = {**self.config_entry.data, **self.config_entry.options}
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(PRICE_ENTITY_SCHEMA), current_values
            ),
        )
