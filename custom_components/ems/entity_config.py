"""Configurable Home Assistant entity dependencies for EMS."""

from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry

from .battery_settings import BATTERY_SETTINGS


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
        "peak_price_entity",
        "ems_config:peak_price",
        "input_number.energy_price_peak",
        ["input_number", "sensor"],
        "grid",
    ),
    EntityField(
        "offpeak_price_entity",
        "ems_config:offpeak_price",
        "input_number.energy_price_offpeak",
        ["input_number", "sensor"],
        "grid",
    ),
    EntityField(
        "grid_power_entity",
        "ems_config:grid_power",
        "sensor.ss_grid_ct_power",
        "sensor",
        "grid",
    ),
    EntityField(
        "grid_peak_energy_entity",
        "ems_config:grid_peak_energy",
        "sensor.daily_energy_evn_peak",
        "sensor",
        "grid",
    ),
    EntityField(
        "grid_offpeak_energy_entity",
        "ems_config:grid_offpeak_energy",
        "sensor.daily_energy_evn_offpeak",
        "sensor",
        "grid",
    ),
    EntityField(
        "grid_tariff_selector_entity",
        "ems_config:grid_tariff_selector",
        "select.daily_energy_evn",
        "select",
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

LEGACY_ENTITY_VALUES = {
    **{field.key: field.legacy_entity_id for field in ENTITY_FIELDS},
    **{setting.legacy_key: setting.legacy_entity for setting in BATTERY_SETTINGS},
}

REQUIRED_ENTITY_KEYS = (
    "grid_charge_permission_entity",
    "battery_charge_mode_entity",
    "battery_charge_capacity_entity",
    "grid_tariff_selector_entity",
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
    return values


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
