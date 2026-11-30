"""EMS custom integration lifecycle."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er

from .const import (
    CHARGE_CAPACITY, CHARGE_MODE, DOMAIN, EVN_SELECTOR, GRID_CHARGE_SWITCH,
    OFFPEAK_WINDOW, PV_WINDOW,
)
from .controller import EmsController
from .sensor import SENSORS

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR]

REQUIRED_MIGRATION_ENTITIES = (
    "input_number.ems_battery_total_capacity_kwh",
    "input_number.ems_battery_empty_percentage",
    "sensor.load_energy_yesterday_pv_peek",
    "sensor.load_energy_non_pv_peek_pre_pv_7d_p90",
    "sensor.essential_load_energy_pv_peek_7d_p90",
    "sensor.essential_load_energy_daily_pv_peek",
    GRID_CHARGE_SWITCH, CHARGE_MODE, CHARGE_CAPACITY, EVN_SELECTOR,
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up native entities only after migration prerequisites exist."""
    registry = er.async_get(hass)
    for entity_id in (OFFPEAK_WINDOW, PV_WINDOW, *(spec.entity_id for spec in SENSORS)):
        domain, object_id = entity_id.split(".", 1)
        registered_id = registry.async_get_entity_id(domain, DOMAIN, object_id)
        if registered_id is not None and registered_id != entity_id:
            raise ConfigEntryNotReady(f"Restore native entity ID {entity_id} (currently {registered_id})")
        existing = registry.async_get(entity_id)
        if (existing and existing.platform != DOMAIN) or (
            existing is None and hass.states.get(entity_id) is not None
        ):
            raise ConfigEntryNotReady(f"Legacy entity ID still occupied: {entity_id}")
    missing = [e for e in REQUIRED_MIGRATION_ENTITIES if hass.states.get(e) is None]
    if missing:
        raise ConfigEntryNotReady("Missing migration entities: " + ", ".join(missing))

    controller = EmsController(hass)
    entry.runtime_data = controller
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    controller.async_start()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload native platforms and cancel automation tasks."""
    controller = entry.runtime_data
    await controller.async_stop()
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        controller.async_start()
        return False
    return True
