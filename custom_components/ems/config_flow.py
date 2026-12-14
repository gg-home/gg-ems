"""EMS configuration and options flows."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback
from homeassistant.helpers import selector

from .battery_settings import BATTERY_SETTINGS
from .const import DOMAIN
from .entity_config import ENTITY_FIELDS_BY_GROUP, entity_values, entry_tariff_plan
from .entity_identity import entity_id_conflicts
from .tariffs import MODELS, TARIFF_PLAN_KEY, Tariff, TariffPlan, choose_model, new_tariff_id, parse_hours
from homeassistant.helpers import entity_registry as er

GROUPS = ("grid", "battery", "solar", "load", "tariffs")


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
    if TARIFF_PLAN_KEY in configured and all(field.key in configured for fields in ENTITY_FIELDS_BY_GROUP.values()
           for field in fields) and all(
               setting.key in configured for setting in BATTERY_SETTINGS
           ):
        options.append("finish")
    return options


class TariffFlowMixin:
    """Shared tariff editor for setup and options, with transactional validation."""

    async def async_step_tariffs(self, user_input=None):
        """Open an editable draft; nothing is persisted before saving the flow."""
        if not hasattr(self, "_tariff_draft"):
            saved = self._entity_values.get(TARIFF_PLAN_KEY)
            self._tariff_draft = (
                TariffPlan.from_dict(saved).as_dict() if saved else {"model": "custom", "tariffs": []}
            )
        return self._tariff_menu()

    def _tariff_menu(self):
        active = [t for t in self._tariff_draft["tariffs"] if t["active"]]
        menu = ["tariff_model"]
        if active:
            menu.append("tariff_edit")
        if self._tariff_draft["model"] == "custom":
            menu.append("tariff_add")
            if active:
                menu.append("tariff_remove")
            if any(not t["active"] for t in self._tariff_draft["tariffs"]):
                menu.append("tariff_restore")
        menu.extend(("tariff_save", "tariff_cancel"))
        names = ", ".join(t["name"] for t in active) or "None"
        return self.async_show_menu(
            step_id="tariffs", menu_options=menu,
            description_placeholders={"model": self._tariff_draft["model"], "tariffs": names},
        )

    async def async_step_tariff_model(self, user_input=None):
        """Choose a preset or continue with a custom set of tariffs."""
        if user_input is not None:
            self._tariff_draft = choose_model(self._tariff_draft, user_input["model"])
            # A single tariff always covers the entire day, even when reactivated.
            if self._tariff_draft["model"] == "single":
                for tariff in self._tariff_draft["tariffs"]:
                    if tariff["active"]:
                        tariff.update(standard_hours="00:00-00:00", daylight_hours="")
            return self._tariff_menu()
        schema = vol.Schema({
            vol.Required("model", default=self._tariff_draft["model"]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=list(MODELS), translation_key="tariff_model",
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
        })
        return self.async_show_form(step_id="tariff_model", data_schema=schema)

    def _tariff_choice(self):
        return vol.Schema({
            vol.Required("tariff_id"): selector.SelectSelector(
                selector.SelectSelectorConfig(options=[
                    selector.SelectOptionDict(value=t["id"], label=t["name"])
                    for t in self._tariff_draft["tariffs"]
                    if t["active"]
                ])
            )
        })

    async def async_step_tariff_edit(self, user_input=None):
        """Select an active tariff to edit without changing its identity."""
        if user_input is not None:
            self._editing_tariff = user_input["tariff_id"]
            return await self.async_step_tariff_details()
        return self.async_show_form(step_id="tariff_edit", data_schema=self._tariff_choice())

    async def async_step_tariff_add(self, user_input=None):
        """Create a new stable tariff identity."""
        self._editing_tariff = None
        return await self.async_step_tariff_details()

    async def async_step_tariff_details(self, user_input=None):
        existing = next((t for t in self._tariff_draft["tariffs"]
                         if t["id"] == self._editing_tariff), None)
        single = self._tariff_draft["model"] == "single"
        errors = {}
        if user_input is not None:
            data = dict(user_input)
            data.setdefault("allow_grid_charge", False)
            data["name"] = data["name"].strip()
            data["standard_hours"] = "00:00-00:00" if single else data["standard_hours"].strip()
            data["daylight_hours"] = "" if single else data.get("daylight_hours", "").strip()
            if not data["name"] or len(data["name"]) > 80:
                errors["name"] = "invalid_name"
            elif any(t["active"] and t["id"] != self._editing_tariff
                     and t["name"].casefold() == data["name"].casefold()
                     for t in self._tariff_draft["tariffs"]):
                errors["name"] = "duplicate_tariff"
            for key in ("standard_hours", "daylight_hours"):
                if key == "daylight_hours" and not data[key]:
                    continue
                try:
                    parse_hours(data[key])
                except ValueError:
                    errors[key] = "invalid_hours"
            if not errors:
                if existing is not None:
                    existing.update(data)
                else:
                    identities = {t["id"] for t in self._tariff_draft["tariffs"]}
                    tariff_id = new_tariff_id(data["name"], identities)
                    self._tariff_draft["tariffs"].append(Tariff(id=tariff_id, **data).as_dict())
                return self._tariff_menu()
        fields = {
            vol.Required("name"): selector.TextSelector(),
            vol.Required("allow_grid_charge", default=(existing or {}).get("allow_grid_charge", False)):
                selector.BooleanSelector(),
            vol.Required("price_entity"): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=["sensor", "input_number"])
            ),
        }
        if not single:
            fields.update({
                vol.Required("standard_hours"): selector.TextSelector(),
                vol.Optional("daylight_hours"): selector.TextSelector(),
            })
        suggested = user_input if user_input is not None else (existing or {})
        return self.async_show_form(
            step_id="tariff_details",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), suggested),
            errors=errors,
        )

    async def async_step_tariff_remove(self, user_input=None):
        """Retire a tariff from future accounting without deleting its meter."""
        if user_input is not None:
            for tariff in self._tariff_draft["tariffs"]:
                if tariff["id"] == user_input["tariff_id"]:
                    tariff["active"] = False
            self._tariff_draft["tariffs"] = [t for t in self._tariff_draft["tariffs"]
                                            if t["active"] or t["price_entity"]]
            return self._tariff_menu()
        return self.async_show_form(step_id="tariff_remove", data_schema=self._tariff_choice())

    async def async_step_tariff_restore(self, user_input=None):
        """Reactivate a retired tariff with its original meter and price source."""
        if user_input is not None:
            for tariff in self._tariff_draft["tariffs"]:
                if tariff["id"] == user_input["tariff_id"]:
                    tariff["active"] = True
            return self._tariff_menu()
        schema = vol.Schema({
            vol.Required("tariff_id"): selector.SelectSelector(
                selector.SelectSelectorConfig(options=[
                    selector.SelectOptionDict(value=t["id"], label=t["name"])
                    for t in self._tariff_draft["tariffs"] if not t["active"]
                ])
            )
        })
        return self.async_show_form(step_id="tariff_restore", data_schema=schema)

    async def async_step_tariff_save(self, user_input=None):
        """Require complete, nonoverlapping coverage for both DST schedules."""
        if user_input is not None:
            return self._tariff_menu()
        errors = {}
        try:
            plan = TariffPlan.from_dict(self._tariff_draft)
            conflicts = entity_id_conflicts(
                (t.meter_id for t in plan.tariffs), er.async_get(self.hass), self.hass.states
            )
            if conflicts:
                errors["base"] = "entity_conflict"
            else:
                self._entity_values[TARIFF_PLAN_KEY] = plan.as_dict()
                del self._tariff_draft
                return self._return_to_main_menu()
        except ValueError as err:
            errors["base"] = str(err)
        return self.async_show_form(
            step_id="tariff_save", data_schema=vol.Schema({}), errors=errors,
            last_step=False,
        )

    async def async_step_tariff_cancel(self, user_input=None):
        """Discard the draft, retaining the previously saved tariff plan."""
        del self._tariff_draft
        return self._return_to_main_menu()

    def _return_to_main_menu(self):
        return self.async_show_menu(
            step_id=self._main_menu_step, menu_options=_user_menu_options(self._entity_values)
        )


class EmsConfigFlow(TariffFlowMixin, config_entries.ConfigFlow, domain=DOMAIN):
    """Set up EMS entity mappings."""

    VERSION = 9
    _main_menu_step = "user"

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
        if "finish" not in _user_menu_options(self._entity_values):
            return self._return_to_main_menu()
        return self.async_create_entry(title="gg-ems", data=self._entity_values)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry):
        """Allow selected entity IDs to be changed after setup."""
        return EmsOptionsFlow()


class EmsOptionsFlow(TariffFlowMixin, config_entries.OptionsFlowWithReload):
    """Manage EMS entity mappings after setup."""

    _main_menu_step = "init"

    async def async_step_init(self, user_input=None):
        """Show the configuration sections."""
        if not hasattr(self, "_entity_values"):
            self._entity_values = entity_values(self.config_entry)
            self._entity_values[TARIFF_PLAN_KEY] = entry_tariff_plan(self.config_entry).as_dict()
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
        if "finish" not in _user_menu_options(self._entity_values):
            return self._return_to_main_menu()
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
