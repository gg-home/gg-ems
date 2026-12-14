"""Configurable Home Assistant entity dependencies for EMS."""

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry

from .battery_settings import BATTERY_SETTINGS
from .tariffs import LEGACY_PRICE_ENTITIES, TARIFF_PLAN_KEY, TariffPlan, legacy_plan


@dataclass(frozen=True)
class EntityField:
    """Describe one external entity selected by the user."""

    key: str
    source_entity_id: str
    legacy_entity_id: str
    domain: str | list[str]
    group: str


ENTITY_FIELDS = (
    EntityField(
        "grid_power_entity",
        "ems_config:grid_power",
        "sensor.ss_grid_ct_power",
        "sensor",
        "grid",
    ),
    EntityField(
        "total_grid_import_energy_entity",
        "ems_config:total_grid_import_energy",
        "sensor.ss_total_grid_import",
        "sensor",
        "grid",
    ),
    EntityField(
        "battery_soc_entity",
        "ems_config:battery_soc",
        "sensor.ss_battery_soc",
        "sensor",
        "battery",
    ),
    EntityField(
        "battery_power_entity",
        "ems_config:battery_power",
        "sensor.ss_battery_power",
        "sensor",
        "battery",
    ),
    EntityField(
        "grid_charge_permission_entity",
        "ems_config:grid_charge_permission",
        "switch.ss_grid_charge_enabled",
        "switch",
        "battery",
    ),
    EntityField(
        "battery_charge_mode_entity",
        "ems_config:battery_charge_mode",
        "select.ss_prog1_charge",
        "select",
        "battery",
    ),
    EntityField(
        "battery_charge_capacity_entity",
        "ems_config:battery_charge_capacity",
        "number.ss_prog1_capacity",
        "number",
        "battery",
    ),
    EntityField(
        "pv_power_entity",
        "ems_config:pv_power",
        "sensor.ss_pv_power",
        "sensor",
        "solar",
    ),
    EntityField(
        "pv_daily_energy_entity",
        "ems_config:pv_daily_energy",
        "sensor.ss_day_pv_energy",
        "sensor",
        "solar",
    ),
    EntityField(
        "pv_forecast_today_entity",
        "ems_config:pv_forecast_today",
        "sensor.solcast_pv_forecast_forecast_today",
        "sensor",
        "solar",
    ),
    EntityField(
        "pv_forecast_remaining_entity",
        "ems_config:pv_forecast_remaining",
        "sensor.solcast_pv_forecast_forecast_remaining_today",
        "sensor",
        "solar",
    ),
    EntityField(
        "load_power_entity",
        "ems_config:load_power",
        "sensor.ss_load_power",
        "sensor",
        "load",
    ),
    EntityField(
        "non_essential_load_power_entity",
        "ems_config:non_essential_load_power",
        "sensor.non_essentials_power",
        "sensor",
        "load",
    ),
    EntityField(
        "total_load_energy_entity",
        "ems_config:total_load_energy",
        "sensor.ss_total_load_energy",
        "sensor",
        "load",
    ),
)

ENTITY_FIELDS_BY_GROUP = {
    group: tuple(field for field in ENTITY_FIELDS if field.group == group)
    for group in ("grid", "battery", "solar", "load")
}

LEGACY_GRID_ENTITIES = {
    "grid_peak_energy_entity": "sensor.daily_energy_evn_peak",
    "grid_offpeak_energy_entity": "sensor.daily_energy_evn_offpeak",
    "grid_tariff_selector_entity": "select.daily_energy_evn",
}

LEGACY_ENTITY_VALUES = {
    **LEGACY_GRID_ENTITIES,
    **LEGACY_PRICE_ENTITIES,
    **{field.key: field.legacy_entity_id for field in ENTITY_FIELDS},
    **{setting.legacy_key: setting.legacy_entity for setting in BATTERY_SETTINGS},
}

REQUIRED_ENTITY_KEYS = (
    "grid_charge_permission_entity",
    "battery_charge_mode_entity",
    "battery_charge_capacity_entity",
    "total_grid_import_energy_entity",
)


def entity_values(entry: ConfigEntry) -> dict[str, str | float]:
    """Return the active external entity selections and numeric settings."""
    saved = {**entry.data, **entry.options}
    values = {
        field.key: saved.get(field.key, field.legacy_entity_id)
        for field in ENTITY_FIELDS
    }
    values.update({
        setting.key: saved[setting.key]
        for setting in BATTERY_SETTINGS if setting.key in saved
    })
    if TARIFF_PLAN_KEY in saved:
        values[TARIFF_PLAN_KEY] = saved[TARIFF_PLAN_KEY]
    return values


def entry_tariff_plan(entry: ConfigEntry) -> TariffPlan:
    """Read the validated schedule, retaining the per-instance upgrade defaults."""
    saved = {**entry.data, **entry.options}
    return (TariffPlan.from_dict(saved[TARIFF_PLAN_KEY])
            if TARIFF_PLAN_KEY in saved else legacy_plan(saved))


def numeric_inputs(entry: ConfigEntry) -> dict[str, float]:
    """Return battery configuration values by their stable source identifiers."""
    values = entity_values(entry)
    return {
        setting.source: setting.validate(values[setting.key])
        for setting in BATTERY_SETTINGS
    }


def entity_id_map(entry: ConfigEntry) -> dict[str, str]:
    """Map stable EMS source identifiers to user-selected entity IDs."""
    values = entity_values(entry)
    return {field.source_entity_id: values[field.key] for field in ENTITY_FIELDS}


def resolve_entity_id(entity_id: str, entity_ids: dict[str, str]) -> str:
    """Resolve an EMS source identifier to its configured Home Assistant entity."""
    return entity_ids.get(entity_id, entity_id)
