"""EMS integration lifecycle."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .const import (
    ACTIVITY_ENTITY_ID,
    CHARGE_CAPACITY,
    CHARGE_MODE,
    CONF_OFFPEAK_PRICE_ENTITY,
    CONF_PEAK_PRICE_ENTITY,
    LEGACY_OFFPEAK_PRICE_ENTITY,
    LEGACY_PEAK_PRICE_ENTITY,
    DOMAIN,
    ENERGY_INTEGRATORS,
    EVN_SELECTOR,
    FINANCIAL_INTEGRATORS,
    GRID_CHARGE_SWITCH,
    OFFPEAK_WINDOW,
    PV_WINDOW,
    SEASON_MODE_ENTITY_ID,
)
from .controller import EmsController
from .entity_identity import entity_id_conflicts
from .meter_specs import METER_ENTITIES
from .naming_migration import async_rename_entities
from .meters import register_meter_calibration, register_meter_groups, unregister_meter_groups
from .sensor import SENSORS
from .statistics_specs import STATISTICS_SENSORS

PLATFORMS = [Platform.SELECT, Platform.SENSOR, Platform.BINARY_SENSOR]

REQUIRED_ENTITIES = (
    "input_number.ems_battery_total_capacity_kwh",
    "input_number.ems_battery_empty_percentage",
    GRID_CHARGE_SWITCH, CHARGE_MODE, CHARGE_CAPACITY, EVN_SELECTOR,
)

ENTITY_IDS = (
    ACTIVITY_ENTITY_ID, OFFPEAK_WINDOW, PV_WINDOW, SEASON_MODE_ENTITY_ID,
    *(spec.entity_id for spec in SENSORS),
    *(spec.entity_id for spec in (*ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS)),
    *(spec.entity_id for spec in METER_ENTITIES),
    *(spec.entity_id for spec in STATISTICS_SENSORS),
)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate existing native EMS entity identities to the naming standard."""
    if entry.version == 1:
        await async_rename_entities(hass, entry)
        hass.config_entries.async_update_entry(entry, version=2)
    if entry.version == 2:
        hass.config_entries.async_update_entry(
            entry,
            data={
                **entry.data,
                CONF_PEAK_PRICE_ENTITY: LEGACY_PEAK_PRICE_ENTITY,
                CONF_OFFPEAK_PRICE_ENTITY: LEGACY_OFFPEAK_PRICE_ENTITY,
            },
            version=3,
        )
    return entry.version == 3


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up EMS entities and start the controller."""
    registry = er.async_get(hass)
    if conflicts := entity_id_conflicts(ENTITY_IDS, registry, hass.states):
        raise ConfigEntryNotReady(conflicts)

    missing = [entity_id for entity_id in REQUIRED_ENTITIES if hass.states.get(entity_id) is None]
    if missing:
        raise ConfigEntryNotReady("Missing required entities: " + ", ".join(missing))

    register_meter_groups(hass)
    controller = EmsController(hass)
    entry.runtime_data = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    register_meter_calibration(hass)
    controller.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload native platforms and cancel automation tasks."""
    controller = entry.runtime_data
    await controller.async_stop()
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        controller.async_start()
        return False
    unregister_meter_groups(hass)
    hass.services.async_remove(DOMAIN, "calibrate")
    return True
