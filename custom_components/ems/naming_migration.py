"""Preserve native registry and Recorder identities during the naming upgrade."""

import asyncio
import logging

from sqlalchemy import select

from homeassistant.components.recorder.db_schema import StatesMeta, StatisticsMeta
from homeassistant.components.recorder.statistics import async_update_statistics_metadata
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er, restore_state
from homeassistant.helpers.entity import entity_sources
from homeassistant.helpers.recorder import get_instance, session_scope

from .const import PV_TARIFF_LABEL
from .meter_specs import METER_ENTITIES, METER_SELECTORS, PV_TARIFFS
from .naming import (
    RENAMES, PV_TARIFF_RENAMES, expected_metadata, metadata_conflicts,
    metadata_mismatches, rename_plan,
)

_LOGGER = logging.getLogger(__name__)


def _read_metadata(recorder, ids):
    """Read metadata identities without modifying the Recorder database."""
    with session_scope(session=recorder.get_session(), read_only=True) as session:
        states = dict(session.execute(
            select(StatesMeta.entity_id, StatesMeta.metadata_id)
            .where(StatesMeta.entity_id.in_(ids))
        ).all())
        statistics = dict(session.execute(
            select(StatisticsMeta.statistic_id, StatisticsMeta.id)
            .where(StatisticsMeta.statistic_id.in_(ids))
        ).all())
    return states, statistics


async def _flush_recorder(recorder):
    """Wait for queued registry events and Recorder commits after HA has started."""
    await asyncio.sleep(0)
    try:
        await asyncio.wait_for(recorder.async_block_till_done(), timeout=30)
    except TimeoutError as err:
        raise ConfigEntryNotReady("Recorder has not finished processing events") from err


def _check_restore(hass, registry, pending, completed):
    """Require intact UUID-based saved states for renamed utility meter counters."""
    meter_ids = {spec.entity_id for spec in METER_ENTITIES if spec.domain == "sensor"}
    restore = restore_state.async_get(hass)
    missing = []
    for spec in (*pending, *completed):
        if spec.new_id not in meter_ids:
            continue
        entity_id = spec.old_id if spec in pending else spec.new_id
        entry = registry.async_get(entity_id)
        stored = restore.async_get_stored_state(entity_id)
        if stored is None or stored.extra_data is None or stored.entity_registry_id != entry.id:
            missing.append(entity_id)
    for entity_id in METER_SELECTORS:
        entry = registry.async_get(entity_id)
        stored = restore.async_get_stored_state(entity_id)
        if (entry is None or stored is None or stored.entity_registry_id != entry.id
                or stored.state.state not in (*PV_TARIFFS, *PV_TARIFF_RENAMES)):
            missing.append(entity_id)
    if missing:
        raise ConfigEntryNotReady("Missing original meter or tariff restore data; do not delete entities: "
                                  + ", ".join(missing))


def _check_external_tariffs(hass, registry):
    """Require labeled external selectors to support the new tariff option names."""
    incompatible = []
    for entry in er.async_entries_for_label(registry, PV_TARIFF_LABEL):
        if entry.domain != "select" or entry.entity_id in METER_SELECTORS or entry.disabled_by:
            continue
        state = hass.states.get(entry.entity_id)
        if state is None or not set(PV_TARIFFS).issubset((state.attributes.get("options") or ())):
            incompatible.append(entry.entity_id)
    if incompatible:
        raise ConfigEntryNotReady("Update external has_pv_tariffs selectors to the corrected options: "
                                  + ", ".join(incompatible))


async def async_rename_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Rename in place and verify Recorder metadata before starting native entities."""
    # Core Recorder processes its queued events only after HA startup completes.
    # Retry the config entry rather than blocking startup or loading new sensors early.
    if not hass.is_running:
        raise ConfigEntryNotReady("EMS naming upgrade will run after Home Assistant startup")
    try:
        recorder = get_instance(hass)
    except KeyError as err:
        raise ConfigEntryNotReady("Recorder is required for the EMS naming upgrade") from err
    if not recorder.async_recorder_ready.is_set() or not recorder.recording:
        raise ConfigEntryNotReady("Recorder is not ready for the EMS naming upgrade")

    registry = er.async_get(hass)
    await _flush_recorder(recorder)
    ids = {entity_id for spec in RENAMES for entity_id in (spec.old_id, spec.new_id)}
    state_meta, stat_meta = await recorder.async_add_executor_job(_read_metadata, recorder, ids)
    try:
        pending, completed = rename_plan(registry, hass.states, entity_sources(hass), entry.entry_id)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    collisions = set(metadata_conflicts(pending, completed, state_meta))
    collisions.update(metadata_conflicts(pending, completed, stat_meta))
    if collisions:
        raise ConfigEntryNotReady("Recorder destination IDs already contain metadata; do not delete history: "
                                  + ", ".join(sorted(collisions)))
    _check_restore(hass, registry, pending, completed)
    _check_external_tariffs(hass, registry)

    expected_states = expected_metadata(pending, completed, state_meta)
    expected_stats = expected_metadata(pending, completed, stat_meta)

    # No await points between the registry checks and the updates.
    for spec in pending:
        registry.async_update_entity(
            spec.old_id, new_entity_id=spec.new_id, new_unique_id=spec.new_unique_id,
            original_name=spec.name, name=None,
        )
        _LOGGER.info("Renamed EMS entity %s -> %s", spec.old_id, spec.new_id)
    # Resume a previous interrupted upgrade whose registry rename was saved
    # before the corresponding Recorder event completed.
    for spec in completed:
        if spec.old_id in state_meta:
            recorder.async_update_states_metadata(spec.old_id, spec.new_id)
        if spec.old_id in stat_meta:
            async_update_statistics_metadata(hass, spec.old_id, new_statistic_id=spec.new_id)

    await _flush_recorder(recorder)
    actual_states, actual_stats = await recorder.async_add_executor_job(_read_metadata, recorder, ids)
    mismatches = set(metadata_mismatches(expected_states, actual_states))
    mismatches.update(metadata_mismatches(expected_stats, actual_stats))
    if mismatches:
        raise ConfigEntryNotReady("Recorder metadata rename has not completed; do not delete history: "
                                  + ", ".join(sorted(mismatches)))
    _LOGGER.info("EMS naming upgrade complete; original Recorder metadata identities verified")
