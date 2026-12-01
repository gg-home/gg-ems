"""EMS custom integration lifecycle."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources

from .const import (
    ACTIVITY_ENTITY_ID, CHARGE_CAPACITY, CHARGE_MODE, DOMAIN, ENERGY_INTEGRATORS, EVN_SELECTOR,
    GRID_CHARGE_SWITCH,
    OFFPEAK_WINDOW, PV_WINDOW, SEASON_MODE_ENTITY_ID, WEIGHTED_ESTIMATES,
    DAILY_COST, FINANCIAL_INTEGRATORS,
)
from .controller import EmsController
from .energy import async_prepare_integrator_handover, transfer_integrator_entries
from .migration import (
    energy_transfer_plan, entity_id_conflicts, yesterday_transfer_plan,
    weighted_estimate_transfer_plan, financial_transfer_plan, daily_cost_transfer_plan,
)
from .meter_migration import meter_transfer_plan
from .meter_specs import METER_ENTITIES
from .meters import (
    async_prepare_meter_handover, register_meter_calibration, register_meter_groups,
    transfer_meter_entries, unregister_meter_groups,
)
from .sensor import SENSORS
from .rolling_statistics import async_prepare_statistics_handover, transfer_statistics_entries
from .statistics_migration import statistics_transfer_plan
from .statistics_specs import STATISTICS_SENSORS
from .template_handover import async_prepare_template_handover, transfer_template_entries
from .yesterday import async_prepare_yesterday_handover, transfer_yesterday_entries

PLATFORMS = [Platform.SELECT, Platform.SENSOR, Platform.BINARY_SENSOR]

REQUIRED_MIGRATION_ENTITIES = (
    "input_number.ems_battery_total_capacity_kwh",
    "input_number.ems_battery_empty_percentage",
    GRID_CHARGE_SWITCH, CHARGE_MODE, CHARGE_CAPACITY, EVN_SELECTOR,
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up native entities only after migration prerequisites exist."""
    registry = er.async_get(hass)
    try:
        transfers = energy_transfer_plan(registry, entity_sources(hass))
        meter_transfers = meter_transfer_plan(registry, entity_sources(hass), entry.entry_id)
        yesterday_transfers = yesterday_transfer_plan(registry, entity_sources(hass), entry.entry_id)
        statistics_transfers = statistics_transfer_plan(registry, entity_sources(hass), entry.entry_id)
        estimate_transfers = weighted_estimate_transfer_plan(registry, entity_sources(hass), entry.entry_id)
        financial_transfers = financial_transfer_plan(registry, entity_sources(hass), entry.entry_id)
        daily_cost_transfers = daily_cost_transfer_plan(registry, entity_sources(hass), entry.entry_id)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    transferring = {
        spec.entity_id for spec in (
            *transfers, *meter_transfers, *yesterday_transfers, *statistics_transfers,
            *estimate_transfers, *financial_transfers, *daily_cost_transfers
        )
    }
    conflicts = entity_id_conflicts(
        (
            ACTIVITY_ENTITY_ID, OFFPEAK_WINDOW, PV_WINDOW, SEASON_MODE_ENTITY_ID,
            *(spec.entity_id for spec in SENSORS if spec.entity_id not in transferring),
            *(spec.entity_id for spec in (*ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS)
              if spec.entity_id not in transferring),
            *(spec.entity_id for spec in METER_ENTITIES if spec.entity_id not in transferring),
            *(spec.entity_id for spec in STATISTICS_SENSORS if spec.entity_id not in transferring),
        ),
        registry,
        hass.states,
    )
    if conflicts:
        raise ConfigEntryNotReady(conflicts)

    missing = [e for e in REQUIRED_MIGRATION_ENTITIES if hass.states.get(e) is None]
    if missing:
        raise ConfigEntryNotReady("Missing migration entities: " + ", ".join(missing))

    await async_prepare_meter_handover(hass, entry, meter_transfers)
    await async_prepare_yesterday_handover(hass, entry, yesterday_transfers)
    await async_prepare_statistics_handover(hass, entry, statistics_transfers)
    await async_prepare_template_handover(hass, entry, estimate_transfers, WEIGHTED_ESTIMATES, "P90")
    await async_prepare_template_handover(hass, entry, daily_cost_transfers, (DAILY_COST,), "daily cost")
    await async_prepare_integrator_handover(hass, entry, financial_transfers, FINANCIAL_INTEGRATORS, "financial")
    await async_prepare_integrator_handover(hass, entry, transfers, ENERGY_INTEGRATORS, "energy")
    # Ownership changes are synchronous after the migration preflights.
    transfer_integrator_entries(hass, entry, transfers)
    transfer_integrator_entries(hass, entry, financial_transfers)
    transfer_template_entries(hass, entry, daily_cost_transfers, "daily cost")
    transfer_meter_entries(hass, entry, meter_transfers)
    transfer_yesterday_entries(hass, entry, yesterday_transfers)
    transfer_statistics_entries(hass, entry, statistics_transfers)
    transfer_template_entries(hass, entry, estimate_transfers, "P90")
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
