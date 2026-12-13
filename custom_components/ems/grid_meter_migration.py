"""Migrate the configured external grid meter without replacing its history."""

import logging

from homeassistant.components.recorder.statistics import async_update_statistics_metadata
from homeassistant.components.utility_meter.const import DATA_TARIFF_SENSORS, DATA_UTILITY
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er, restore_state
from homeassistant.helpers.entity import entity_sources
from homeassistant.helpers.recorder import get_instance

from .const import DOMAIN
from .entity_config import LEGACY_GRID_ENTITIES
from .grid_meter_plan import (
    grid_rename_specs, plan_grid_transfer, validate_meter_configuration,
)
from .meter_specs import GRID_TARIFFS
from .naming import expected_metadata, metadata_conflicts, metadata_mismatches
from .naming_migration import _flush_recorder, _read_metadata

_LOGGER = logging.getLogger(__name__)
MIGRATION_KEY = "grid_meter_migration"
SOURCE_KEY = "total_grid_import_energy_entity"


def _capture_source(hass, registry, pending):
    """Resolve the actual source and identities before the old helper is unloaded."""
    legacy = pending["legacy"]
    selector_id = legacy["grid_tariff_selector_entity"]
    sensors = {
        legacy["grid_peak_energy_entity"]: "peak",
        legacy["grid_offpeak_energy_entity"]: "offpeak",
    }
    groups = [
        (key, group) for key, group in hass.data[DATA_UTILITY].items()
        if group.get("tariff_entity") == selector_id
        or {sensor.entity_id for sensor in group.get(DATA_TARIFF_SENSORS, ())} == set(sensors)
    ]
    if len(groups) != 1:
        raise ConfigEntryNotReady(
            "Grid migration: restore the original utility meter and its configured selector "
            f"{selector_id}; the source must be discovered before unloading it"
        )
    group_key, group = groups[0]
    entries = {entity_id: registry.async_get(entity_id) for entity_id in (*sensors, selector_id)}
    if any(item is None or item.platform != "utility_meter" for item in entries.values()):
        raise ConfigEntryNotReady(
            "Grid migration: all three original utility meter entities must have registry "
            "identities (YAML meters require a unique_id). Do not delete the old entities."
        )
    if {sensor.entity_id for sensor in group.get(DATA_TARIFF_SENSORS, ())} != set(sensors):
        raise ConfigEntryNotReady("Grid migration: the selected sensors do not belong to one meter")
    for entity_id, tariff in sensors.items():
        state = hass.states.get(entity_id)
        if state is None or state.attributes.get("tariff") != tariff:
            raise ConfigEntryNotReady(f"Grid migration: incorrect or unavailable tariff sensor {entity_id}")
    state = hass.states.get(selector_id)
    if state is None or set(state.attributes.get("options", ())) != set(GRID_TARIFFS):
        raise ConfigEntryNotReady("Grid migration: the original selector must offer peak and offpeak")
    owners = {item.config_entry_id for item in entries.values()}
    if len(owners) != 1:
        raise ConfigEntryNotReady("Grid migration: original entities have different config entry owners")
    owner = owners.pop()
    helper = hass.config_entries.async_get_entry(owner) if owner else None
    if owner and (helper is None or helper.domain != "utility_meter"):
        raise ConfigEntryNotReady("Grid migration: invalid original helper owner")
    if helper and {item.entity_id for item in er.async_entries_for_config_entry(registry, owner)} != set(entries):
        raise ConfigEntryNotReady("Grid migration: the original helper has other entities; refusing transfer")
    settings = helper.options if helper else group
    try:
        validate_meter_configuration(settings)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    source = er.async_resolve_entity_id(registry, group.get("source", ""))
    if not source or not source.startswith("sensor.") or source in entries:
        raise ConfigEntryNotReady("Grid migration: cannot resolve the original grid import energy source")
    source_state = hass.states.get(source)
    if source_state is None or source_state.attributes.get("unit_of_measurement") != "kWh":
        raise ConfigEntryNotReady(f"Grid migration: source {source} must report energy in kWh")
    return {
        **pending, "source": source, "group_key": group_key, "owner": owner,
        "registry_ids": {key: item.id for key, item in entries.items()},
    }


async def async_migrate_grid_meter(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Transfer the original registry UUIDs and Recorder metadata, or stop safely."""
    pending = entry.data.get(MIGRATION_KEY)
    if pending is None:
        return
    if not hass.is_running:
        raise ConfigEntryNotReady("Grid migration will run after Home Assistant startup")
    registry = er.async_get(hass)
    if "source" not in pending:
        pending = _capture_source(hass, registry, pending)
        hass.config_entries.async_update_entry(entry, data={
            **entry.data, MIGRATION_KEY: pending, SOURCE_KEY: pending["source"],
        })
        _LOGGER.warning("Grid migration captured source %s and original identities", pending["source"])

    if pending["group_key"] in hass.data[DATA_UTILITY]:
        raise ConfigEntryNotReady(
            "Grid migration: source and identities saved. Disable the original Utility Meter "
            "helper (or remove only its YAML definition and restart); do not delete the "
            "helper or its entity registry entries. EMS will retry."
        )
    if pending["owner"]:
        helper = hass.config_entries.async_get_entry(pending["owner"])
        if helper is None or helper.disabled_by is None:
            raise ConfigEntryNotReady("Grid migration: disable, do not delete, the original helper")

    try:
        recorder = get_instance(hass)
    except KeyError as err:
        raise ConfigEntryNotReady("Grid migration requires Recorder") from err
    if not recorder.async_recorder_ready.is_set() or not recorder.recording:
        raise ConfigEntryNotReady("Grid migration is waiting for Recorder")
    await _flush_recorder(recorder)

    specs = grid_rename_specs(pending["legacy"])
    try:
        transfers, completed = plan_grid_transfer(
            specs, pending["registry_ids"], registry, hass.states,
            entity_sources(hass), entry.entry_id,
        )
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    restore = restore_state.async_get(hass)
    for spec in (*transfers, *completed):
        current_id = spec.old_id if spec in transfers else spec.new_id
        stored = restore.async_get_stored_state(current_id)
        if (stored is None or stored.entity_registry_id != pending["registry_ids"][spec.old_id]
                or (spec.domain == "sensor" and stored.extra_data is None)
                or (spec.domain == "select" and stored.state.state not in GRID_TARIFFS)):
            raise ConfigEntryNotReady(
                f"Grid migration: original restore data missing for {current_id}; do not reset or delete it"
            )

    ids = {identity for spec in specs for identity in (spec.old_id, spec.new_id)}
    state_meta, stat_meta = await recorder.async_add_executor_job(_read_metadata, recorder, ids)
    # A user may already have the desired entity ID; no Recorder rename is needed then.
    renamed = tuple(spec for spec in transfers if spec.old_id != spec.new_id)
    resumed = tuple(spec for spec in completed if spec.old_id != spec.new_id)
    conflicts = set(metadata_conflicts(renamed, resumed, state_meta))
    conflicts.update(metadata_conflicts(renamed, resumed, stat_meta))
    if conflicts:
        raise ConfigEntryNotReady("Grid migration: destination already has unrelated history: "
                                  + ", ".join(sorted(conflicts)))
    expected_states = expected_metadata(renamed, resumed, state_meta)
    expected_stats = expected_metadata(renamed, resumed, stat_meta)
    for spec in specs:
        if spec.old_id == spec.new_id:
            if spec.old_id in state_meta:
                expected_states[spec.new_id] = state_meta[spec.old_id]
            if spec.old_id in stat_meta:
                expected_stats[spec.new_id] = stat_meta[spec.old_id]

    # Revalidate registry after the Recorder await; no awaits between validation and updates.
    try:
        if plan_grid_transfer(specs, pending["registry_ids"], registry, hass.states,
                              entity_sources(hass), entry.entry_id) != (transfers, completed):
            raise ValueError("Grid migration: registry changed during preflight")
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    for spec in transfers:
        original = registry.async_get(spec.old_id)
        if original.platform != DOMAIN:
            registry.async_update_entity_platform(
                spec.old_id, DOMAIN, new_config_entry_id=entry.entry_id,
                new_unique_id=spec.new_unique_id, new_device_id=None,
            )
        updates = {"original_name": spec.name, "name": None, "disabled_by": None}
        if spec.old_id != spec.new_id:
            updates["new_entity_id"] = spec.new_id
        registry.async_update_entity(spec.old_id, **updates)
        _LOGGER.info("Grid migration transferred %s to %s", spec.old_id, spec.new_id)
    for spec in resumed:
        if spec.old_id in state_meta:
            recorder.async_update_states_metadata(spec.old_id, spec.new_id)
        if spec.old_id in stat_meta:
            async_update_statistics_metadata(hass, spec.old_id, new_statistic_id=spec.new_id)
    await _flush_recorder(recorder)
    actual_states, actual_stats = await recorder.async_add_executor_job(_read_metadata, recorder, ids)
    mismatches = set(metadata_mismatches(expected_states, actual_states))
    mismatches.update(metadata_mismatches(expected_stats, actual_stats))
    if mismatches:
        raise ConfigEntryNotReady("Grid migration: Recorder transfer not verified: "
                                  + ", ".join(sorted(mismatches)))
    data, options = dict(entry.data), dict(entry.options)
    for key in LEGACY_GRID_ENTITIES:
        data.pop(key, None)
        options.pop(key, None)
    data.pop(MIGRATION_KEY, None)
    data[SOURCE_KEY] = pending["source"]
    options.pop(SOURCE_KEY, None)
    hass.config_entries.async_update_entry(entry, data=data, options=options)
    _LOGGER.info("Grid migration complete; original Recorder metadata identities verified")
