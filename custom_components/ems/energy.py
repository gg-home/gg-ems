"""Native energy integrators and the one-time YAML ownership handover."""

from datetime import timedelta
import logging

from homeassistant.components.integration.sensor import (
    IntegrationSensor,
    IntegrationSensorExtraStoredData,
)
from homeassistant.config import async_hass_config_yaml
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import entity_registry as er, restore_state
from homeassistant.helpers.entity import entity_sources

from .const import DOMAIN, ENERGY_INTEGRATORS, FINANCIAL_INTEGRATORS, EnergyIntegratorSpec
from .migration import energy_transfer_plan, legacy_energy_yaml_ids, valid_energy_restore

_LOGGER = logging.getLogger(__name__)


def energy_integrator(spec: EnergyIntegratorSpec) -> IntegrationSensor:
    """Reuse the core integral sensor with exactly the legacy YAML settings."""
    sensor = IntegrationSensor(
        integration_method=spec.method,
        name=spec.name,
        round_digits=spec.round_digits,
        source_entity=spec.source,
        unique_id=spec.unique_id,
        device_class=None,
        unit_prefix=spec.unit_prefix,
        unit_time=UnitOfTime.HOURS,
        max_sub_interval=(timedelta(minutes=spec.max_sub_interval_minutes)
                          if spec.max_sub_interval_minutes is not None else None),
    )
    sensor.entity_id = spec.entity_id
    return sensor


def _restorable(hass: HomeAssistant, spec: EnergyIntegratorSpec) -> bool:
    """Validate core restore data before changing an existing registry entry."""
    data = restore_state.async_get(hass)
    # Core 2026.11 indexes stored states by registry ID; older releases used IDs.
    get_stored = getattr(data, "async_get_stored_state", None)
    stored = (
        get_stored(spec.entity_id) if get_stored is not None
        else data.last_states.get(spec.entity_id)
    )
    if stored is None or stored.extra_data is None:
        return False
    try:
        restored = IntegrationSensorExtraStoredData.from_dict(stored.extra_data.as_dict())
        return valid_energy_restore(restored, spec.source, spec.unit)
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False


async def async_prepare_integrator_handover(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[EnergyIntegratorSpec, ...],
    specs: tuple[EnergyIntegratorSpec, ...], group: str,
) -> None:
    """Check all legacy integrators before any ownership change."""
    registry = er.async_get(hass)
    if not transfers and (specs == ENERGY_INTEGRATORS or all(
        registry.async_get(spec.entity_id) is not None for spec in specs
    )):
        return

    if transfers and not hasattr(registry, "async_update_entity_platform"):
        raise ConfigEntryNotReady("Home Assistant does not support registry ownership transfer")

    try:
        config = await async_hass_config_yaml(hass)
    except (HomeAssistantError, OSError) as err:
        raise ConfigEntryNotReady(f"Cannot verify legacy {group} YAML was removed") from err
    if remaining := legacy_energy_yaml_ids(config, specs):
        raise ConfigEntryNotReady(
            f"Remove the legacy {group} integration sensor definitions before restarting: "
            + ", ".join(sorted(remaining))
        )

    # Recheck after the asynchronous YAML read. Never transfer an active entity.
    try:
        current = energy_transfer_plan(
            registry, entity_sources(hass), specs,
            entry.entry_id if specs == FINANCIAL_INTEGRATORS else None,
        )
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    if current != transfers:
        raise ConfigEntryNotReady(f"Legacy {group} registry changed during migration; retrying")

    missing = [spec.entity_id for spec in transfers if not _restorable(hass, spec)]
    if missing:
        raise ConfigEntryNotReady(
            f"Legacy {group} restore data missing or invalid; restore the backup or "
            "restore the legacy YAML and restart cleanly. Do not delete registry entries: "
            + ", ".join(missing)
        )

def transfer_integrator_entries(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[EnergyIntegratorSpec, ...]
) -> None:
    """Transfer validated unloaded entries, preserving restore identity."""
    registry = er.async_get(hass)
    for spec in transfers:
        registry.async_update_entity_platform(
            spec.entity_id,
            DOMAIN,
            new_config_entry_id=entry.entry_id,
            new_unique_id=spec.unique_id,
        )
        _LOGGER.info("Transferred legacy energy integrator in place: %s", spec.entity_id)


async def async_transfer_energy_integrators(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[EnergyIntegratorSpec, ...]
) -> None:
    """Retain the original energy migration interface."""
    await async_prepare_integrator_handover(hass, entry, transfers, ENERGY_INTEGRATORS, "energy")
    transfer_integrator_entries(hass, entry, transfers)
