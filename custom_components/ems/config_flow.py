"""EMS configuration and options flows."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers import selector

from .battery_settings import BATTERY_SETTINGS
from .const import DOMAIN
from .entity_config import ENTITY_FIELDS_BY_GROUP, entity_values

GROUPS = ("grid", "battery", "solar", "load")


def _schema_for_group(group: str) -> vol.Schema:
    """Build the selectors for one configuration section."""
    fields = {
        vol.Required(field.key): selector.EntitySelector(
            selector.EntitySelectorConfig(domain=field.domain)
        )
        for field in ENTITY_FIELDS_BY_GROUP[group]
    }
    if group == "battery":
        fields.update({
            vol.Required(setting.key): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=setting.minimum,
                    max=setting.maximum,
                    step=setting.step,
                    unit_of_measurement=setting.unit,
                    mode=selector.NumberSelectorMode.BOX,
                )
            )
            for setting in BATTERY_SETTINGS
        })
    return vol.Schema(fields)


def _user_menu_options(values: dict[str, str | float]) -> list[str]:
    """Show Finish only after every entity group has been configured."""
    configured = set(values)
    options = list(GROUPS)
    if all(field.key in configured for fields in ENTITY_FIELDS_BY_GROUP.values()
           for field in fields) and all(
               setting.key in configured for setting in BATTERY_SETTINGS
           ):
        options.append("finish")
    return options


class EmsConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Set up EMS entity mappings."""

    VERSION = 6

    async def async_step_user(self, user_input=None):
        """Start the grouped EMS entity configuration."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        self._entity_values: dict[str, str | float] = {}
        return self.async_show_menu(
            step_id="user",
            menu_options=_user_menu_options(self._entity_values),
        )

    async def async_step_grid(self, user_input=None):
        """Configure grid tariff entities."""
        if user_input is not None:
            self._entity_values.update(user_input)
            return self.async_show_menu(
                step_id="user",
                menu_options=_user_menu_options(self._entity_values),
            )
        return self.async_show_form(
            step_id="grid",
            data_schema=_schema_for_group("grid"),
        )

    async def async_step_battery(self, user_input=None):
        """Configure battery and inverter entities."""
        if user_input is not None:
            self._entity_values.update(user_input)
            return self.async_show_menu(
                step_id="user",
                menu_options=_user_menu_options(self._entity_values),
            )
        return self.async_show_form(
            step_id="battery",
            data_schema=_schema_for_group("battery"),
        )

    async def async_step_solar(self, user_input=None):
        """Configure solar and forecast entities."""
        if user_input is not None:
            self._entity_values.update(user_input)
            return self.async_show_menu(
                step_id="user",
                menu_options=_user_menu_options(self._entity_values),
            )
        return self.async_show_form(
            step_id="solar",
            data_schema=_schema_for_group("solar"),
        )

    async def async_step_load(self, user_input=None):
        """Configure load measurement entities."""
        if user_input is not None:
            self._entity_values.update(user_input)
            return self.async_show_menu(
                step_id="user",
                menu_options=_user_menu_options(self._entity_values),
            )
        return self.async_show_form(
            step_id="load",
            data_schema=_schema_for_group("load"),
        )

    async def async_step_finish(self, user_input=None):
        """Create the EMS config entry after all sections are complete."""
        return self.async_create_entry(title="gg-ems", data=self._entity_values)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry):
        """Allow selected entity IDs to be changed after setup."""
        return EmsOptionsFlow()


class EmsOptionsFlow(config_entries.OptionsFlowWithReload):
    """Manage EMS entity mappings after setup."""

    async def async_step_init(self, user_input=None):
        """Show the configuration sections."""
        if not hasattr(self, "_entity_values"):
            self._entity_values = entity_values(self.config_entry)
        return self.async_show_menu(
            step_id="init",
            menu_options=_user_menu_options(self._entity_values),
        )

    async def async_step_grid(self, user_input=None):
        """Configure grid tariff entities."""
        return await self._async_configure_group("grid", user_input)

    async def async_step_battery(self, user_input=None):
        """Configure battery and inverter entities."""
        return await self._async_configure_group("battery", user_input)

    async def async_step_solar(self, user_input=None):
        """Configure solar and forecast entities."""
        return await self._async_configure_group("solar", user_input)

    async def async_step_load(self, user_input=None):
        """Configure load measurement entities."""
        return await self._async_configure_group("load", user_input)

    async def async_step_finish(self, user_input=None):
        """Save the complete mapping and reload EMS."""
        return self.async_create_entry(data=self._entity_values)

    async def _async_configure_group(self, group: str, user_input=None):
        """Update one section and return to the configuration menu."""
        if user_input is not None:
            self._entity_values.update(user_input)
            return self.async_show_menu(
                step_id="init",
                menu_options=_user_menu_options(self._entity_values),
            )
        return self.async_show_form(
            step_id=group,
            data_schema=self.add_suggested_values_to_schema(
                _schema_for_group(group), self._entity_values
            ),
        )
