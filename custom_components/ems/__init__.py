"""EMS integration lifecycle."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .battery_settings import BATTERY_SETTINGS, resolve_battery_settings
from .const import (
    ACTIVITY_ENTITY_ID,
    DOMAIN,
    ENERGY_INTEGRATORS,
    FINANCIAL_INTEGRATORS,
    GRID_CHARGE_ALLOWED,
    OFFPEAK_WINDOW,
    PV_WINDOW,
    SEASON_MODE_ENTITY_ID,
)
from .controller import EmsController
from .entity_config import (
    LEGACY_ENTITY_VALUES,
    LEGACY_GRID_ENTITIES,
    REQUIRED_ENTITY_KEYS,
    entity_id_map,
    entity_values,
    entry_tariff_plan,
)
from .entity_identity import entity_id_conflicts
from .grid_meter_migration import (
    MIGRATION_KEY, METER_SETTINGS_KEY, async_migrate_grid_meter,
)
from .meter_specs import GRID_METER_ENTITIES, configured_meter_entities
from .tariffs import TARIFF_PLAN_KEY, legacy_plan, migrate_charge_permissions
from .naming_migration import async_rename_entities
from .meters import register_meter_calibration, register_meter_groups, unregister_meter_groups
from .sensor import SENSORS, tariff_sensors
from .statistics_specs import STATISTICS_SENSORS

PLATFORMS = [Platform.SELECT, Platform.SENSOR, Platform.BINARY_SENSOR]

ENTITY_IDS = (
    ACTIVITY_ENTITY_ID, OFFPEAK_WINDOW, GRID_CHARGE_ALLOWED, PV_WINDOW, SEASON_MODE_ENTITY_ID,
    *(spec.entity_id for spec in SENSORS),
    *(spec.entity_id for spec in (*ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS)),
    *(spec.entity_id for spec in STATISTICS_SENSORS),
)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate EMS entity identities and configured external source mappings."""
    if entry.version == 1:
        await async_rename_entities(hass, entry)
        hass.config_entries.async_update_entry(entry, version=2)
    if entry.version == 2:
        data = dict(entry.data)
        data.setdefault("peak_price_entity", LEGACY_ENTITY_VALUES["peak_price_entity"])
        data.setdefault("offpeak_price_entity", LEGACY_ENTITY_VALUES["offpeak_price_entity"])
        hass.config_entries.async_update_entry(entry, data=data, version=3)
    if entry.version == 3:
        data = dict(entry.data)
        for key, entity_id in LEGACY_ENTITY_VALUES.items():
            data.setdefault(key, entity_id)
        hass.config_entries.async_update_entry(entry, data=data, version=4)
    if entry.version == 4:
        # Helper states may not be restored until setup; convert them there.
        hass.config_entries.async_update_entry(entry, version=5)
    if entry.version == 5:
        # Rename only the previous default title; preserve custom entry titles.
        title = "gg-ems" if entry.title == "EMS" else entry.title
        hass.config_entries.async_update_entry(entry, title=title, version=6)
    if entry.version == 6:
        data = dict(entry.data)
        saved = {**data, **entry.options}
        data[MIGRATION_KEY] = {
            "legacy": {key: saved.get(key, default)
                       for key, default in LEGACY_GRID_ENTITIES.items()}
        }
        hass.config_entries.async_update_entry(entry, data=data, version=7)
    if entry.version == 7:
        data, options = dict(entry.data), dict(entry.options)
        data[TARIFF_PLAN_KEY] = legacy_plan({**data, **options}).as_dict()
        options.pop(TARIFF_PLAN_KEY, None)
        hass.config_entries.async_update_entry(entry, data=data, options=options, version=8)
    if entry.version == 8:
        data, options = dict(entry.data), dict(entry.options)
        saved = {**data, **options}
        try:
            plan = (migrate_charge_permissions(saved[TARIFF_PLAN_KEY])
                    if TARIFF_PLAN_KEY in saved else legacy_plan(saved))
        except (ValueError, KeyError, TypeError):
            return False
        data[TARIFF_PLAN_KEY] = plan.as_dict()
        options.pop(TARIFF_PLAN_KEY, None)
        hass.config_entries.async_update_entry(entry, data=data, options=options, version=9)
    return entry.version == 9


def _migrate_battery_settings(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Copy the selected helpers' actual values before detaching them."""
    data = dict(entry.data)
    options = dict(entry.options)
    saved = {**data, **options}

    def read_legacy(entity_id: str) -> object:
        state = hass.states.get(entity_id)
        return state.state if state else None

    try:
        numbers = resolve_battery_settings(saved, read_legacy)
    except ValueError as err:
        raise ConfigEntryNotReady(
            f"{err}. Restore the previous helper or enter the value in EMS Battery configuration."
        ) from err

    for setting in BATTERY_SETTINGS:
        if setting.key not in options:
            data[setting.key] = numbers[setting.key]
        data.pop(setting.legacy_key, None)
        options.pop(setting.legacy_key, None)
    if data != entry.data or options != entry.options:
        hass.config_entries.async_update_entry(entry, data=data, options=options)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up EMS entities and start the controller."""
    registry = er.async_get(hass)
    try:
        plan = entry_tariff_plan(entry)
    except (ValueError, TypeError, KeyError) as err:
        raise ConfigEntryNotReady(f"Invalid grid tariff configuration: {err}") from err
    entity_ids_to_check = (*ENTITY_IDS, *(s.entity_id for s in configured_meter_entities(plan)),
                           *(s.entity_id for s in tariff_sensors(plan)))
    # Check unrelated EMS entities and inverter inputs before disabling the old
    # helper. Grid destinations are validated by the migration itself.
    grid_ids = {spec.entity_id for spec in GRID_METER_ENTITIES}
    if conflicts := entity_id_conflicts(
        (entity_id for entity_id in entity_ids_to_check if entity_id not in grid_ids),
        registry, hass.states,
    ):
        raise ConfigEntryNotReady(conflicts)
    _migrate_battery_settings(hass, entry)
    values = entity_values(entry)
    missing_controls = [
        values[key] for key in REQUIRED_ENTITY_KEYS
        if key != "total_grid_import_energy_entity" and hass.states.get(values[key]) is None
    ]
    if missing_controls:
        raise ConfigEntryNotReady("Missing required entities: " + ", ".join(missing_controls))
    await async_migrate_grid_meter(hass, entry)
    if conflicts := entity_id_conflicts(entity_ids_to_check, registry, hass.states):
        raise ConfigEntryNotReady(conflicts)
    values = entity_values(entry)
    required_entity_ids = [values[key] for key in REQUIRED_ENTITY_KEYS]
    missing = [entity_id for entity_id in required_entity_ids if hass.states.get(entity_id) is None]
    if missing:
        raise ConfigEntryNotReady("Missing required entities: " + ", ".join(missing))

    entity_ids = entity_id_map(entry)
    register_meter_groups(hass, entity_ids, entry.data.get(METER_SETTINGS_KEY), plan)
    controller = EmsController(hass, entity_ids, plan)
    entry.runtime_data = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    register_meter_calibration(hass)
    controller.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload native platforms and cancel controller tasks."""
    controller = entry.runtime_data
    await controller.async_stop()
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        controller.async_start()
        return False
    unregister_meter_groups(hass)
    hass.services.async_remove(DOMAIN, "calibrate")
    return True
