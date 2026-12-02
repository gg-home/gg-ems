"""One-time native entity naming map for configuration entry version 2."""

from dataclasses import dataclass

from .const import DOMAIN


@dataclass(frozen=True)
class RenameSpec:
    old_key: str
    new_key: str
    name: str

    @property
    def old_unique_id(self) -> str:
        return f"ems_{self.old_key}"

    @property
    def new_unique_id(self) -> str:
        return f"ems_{self.new_key}"

    @property
    def old_id(self) -> str:
        return f"sensor.{self.old_unique_id}"

    @property
    def new_id(self) -> str:
        return f"sensor.{self.new_unique_id}"


RENAMES = (
    RenameSpec("pv_energy_production_daily", "pv_energy_daily", "EMS PV Energy Daily"),
    RenameSpec("daily_grid_energy_cost", "grid_cost_daily", "EMS Grid Cost Daily"),
    RenameSpec("battery_night_charge_today", "battery_night_charge_target_soc", "EMS Battery Night Charge Target SOC"),
    RenameSpec("required_night_energy", "battery_night_charge_required_energy", "EMS Battery Night Charge Required Energy"),
    RenameSpec("required_charge_hours", "battery_night_charge_required_hours", "EMS Battery Night Charge Required Hours"),
    RenameSpec("essential_energy_remaining_pv_peek", "essential_energy_remaining_pv_peak", "EMS Essential Energy Remaining PV Peak"),
    RenameSpec("load_energy_daily_pv_peek", "load_energy_daily_pv_peak", "EMS Load Energy Daily PV Peak"),
    RenameSpec("load_energy_daily_pv_offpeek", "load_energy_daily_pv_offpeak", "EMS Load Energy Daily PV Offpeak"),
    RenameSpec("load_energy_daily_non_pv_peek", "load_energy_daily_non_pv_peak", "EMS Load Energy Daily Non-PV Peak"),
    RenameSpec("load_energy_daily_non_pv_peek_pre_pv", "load_energy_daily_non_pv_peak_pre_pv", "EMS Load Energy Daily Non-PV Peak Pre-PV"),
    RenameSpec("load_energy_daily_non_pv_offpeek", "load_energy_daily_non_pv_offpeak", "EMS Load Energy Daily Non-PV Offpeak"),
    RenameSpec("essential_load_energy_daily_pv_peek", "essential_load_energy_daily_pv_peak", "EMS Essential Load Energy Daily PV Peak"),
    RenameSpec("essential_load_energy_daily_pv_offpeek", "essential_load_energy_daily_pv_offpeak", "EMS Essential Load Energy Daily PV Offpeak"),
    RenameSpec("essential_load_energy_daily_non_pv_peek", "essential_load_energy_daily_non_pv_peak", "EMS Essential Load Energy Daily Non-PV Peak"),
    RenameSpec("essential_load_energy_daily_non_pv_peek_pre_pv", "essential_load_energy_daily_non_pv_peak_pre_pv", "EMS Essential Load Energy Daily Non-PV Peak Pre-PV"),
    RenameSpec("essential_load_energy_daily_non_pv_offpeek", "essential_load_energy_daily_non_pv_offpeak", "EMS Essential Load Energy Daily Non-PV Offpeak"),
    RenameSpec("non_essential_load_energy_daily_pv_peek", "non_essential_load_energy_daily_pv_peak", "EMS Non-Essential Load Energy Daily PV Peak"),
    RenameSpec("non_essential_load_energy_daily_pv_offpeek", "non_essential_load_energy_daily_pv_offpeak", "EMS Non-Essential Load Energy Daily PV Offpeak"),
    RenameSpec("non_essential_load_energy_daily_non_pv_peek", "non_essential_load_energy_daily_non_pv_peak", "EMS Non-Essential Load Energy Daily Non-PV Peak"),
    RenameSpec("non_essential_load_energy_daily_non_pv_peek_pre_pv", "non_essential_load_energy_daily_non_pv_peak_pre_pv", "EMS Non-Essential Load Energy Daily Non-PV Peak Pre-PV"),
    RenameSpec("non_essential_load_energy_daily_non_pv_offpeek", "non_essential_load_energy_daily_non_pv_offpeak", "EMS Non-Essential Load Energy Daily Non-PV Offpeak"),
    RenameSpec("load_energy_yesterday_non_pv_offpeek", "load_energy_yesterday_non_pv_offpeak", "EMS Load Energy Yesterday Non-PV Offpeak"),
    RenameSpec("load_energy_yesterday_non_pv_peek", "load_energy_yesterday_non_pv_peak", "EMS Load Energy Yesterday Non-PV Peak"),
    RenameSpec("load_energy_yesterday_non_pv_peek_pre_pv", "load_energy_yesterday_non_pv_peak_pre_pv", "EMS Load Energy Yesterday Non-PV Peak Pre-PV"),
    RenameSpec("load_energy_yesterday_pv_peek", "load_energy_yesterday_pv_peak", "EMS Load Energy Yesterday PV Peak"),
    RenameSpec("essential_load_energy_yesterday_pv_peek", "essential_load_energy_yesterday_pv_peak", "EMS Essential Load Energy Yesterday PV Peak"),
    RenameSpec("load_energy_non_pv_peek_pre_pv_7d_max", "load_energy_non_pv_peak_pre_pv_7d_max", "EMS Load Energy Non-PV Peak Pre-PV 7d Max"),
    RenameSpec("load_energy_non_pv_peek_pre_pv_7d_mean", "load_energy_non_pv_peak_pre_pv_7d_mean", "EMS Load Energy Non-PV Peak Pre-PV 7d Mean"),
    RenameSpec("essential_load_energy_pv_peek_7d_max", "essential_load_energy_pv_peak_7d_max", "EMS Essential Load Energy PV Peak 7d Max"),
    RenameSpec("essential_load_energy_pv_peek_7d_mean", "essential_load_energy_pv_peak_7d_mean", "EMS Essential Load Energy PV Peak 7d Mean"),
    RenameSpec("load_energy_non_pv_peek_pre_pv_3d_max", "load_energy_non_pv_peak_pre_pv_3d_max", "EMS Load Energy Non-PV Peak Pre-PV 3d Max"),
    RenameSpec("load_energy_pv_peek_3d_mean", "load_energy_pv_peak_3d_mean", "EMS Load Energy PV Peak 3d Mean"),
    RenameSpec("load_energy_non_pv_peek_pre_pv_7d_p90", "load_energy_non_pv_peak_pre_pv_7d_p90", "EMS Load Energy Non-PV Peak Pre-PV 7d P90"),
    RenameSpec("essential_load_energy_pv_peek_7d_p90", "essential_load_energy_pv_peak_7d_p90", "EMS Essential Load Energy PV Peak 7d P90"),
)

PV_TARIFF_RENAMES = {
    "pv_peek": "pv_peak",
    "pv_offpeek": "pv_offpeak",
    "non_pv_peek": "non_pv_peak",
    "non_pv_peek_pre_pv": "non_pv_peak_pre_pv",
    "non_pv_offpeek": "non_pv_offpeak",
}


def rename_plan(registry, states, loaded_entities, entry_id):
    """Require the exact existing registry entries, or their completed replacements."""
    pending = []
    completed = []
    errors = []
    for spec in RENAMES:
        old = registry.async_get(spec.old_id)
        new = registry.async_get(spec.new_id)
        old_id = registry.async_get_entity_id("sensor", DOMAIN, spec.old_unique_id)
        new_id = registry.async_get_entity_id("sensor", DOMAIN, spec.new_unique_id)
        if old is not None and (
            old_id == spec.old_id and old.platform == DOMAIN
            and old.config_entry_id == entry_id and old.unique_id == spec.old_unique_id
            and new is None and new_id is None and states.async_available(spec.new_id)
            and spec.old_id not in loaded_entities
        ):
            pending.append(spec)
        elif old is None and old_id is None and new is not None and (
            new_id == spec.new_id and new.platform == DOMAIN
            and new.config_entry_id == entry_id and new.unique_id == spec.new_unique_id
            and spec.new_id not in loaded_entities
        ):
            completed.append(spec)
        else:
            errors.append(f"{spec.old_id} -> {spec.new_id}")
    if errors:
        raise ValueError("Missing, occupied, renamed or loaded EMS registry identities: " + ", ".join(errors))
    return tuple(pending), tuple(completed)


def metadata_conflicts(pending, completed, metadata):
    """Do not join unrelated state history or statistics at a destination ID."""
    conflicts = []
    for spec in pending:
        if spec.new_id in metadata:
            conflicts.append(spec.new_id)
    for spec in completed:
        if spec.old_id in metadata and spec.new_id in metadata:
            conflicts.append(spec.new_id)
    return tuple(conflicts)


def expected_metadata(pending, completed, metadata):
    """Record which metadata IDs must survive each rename."""
    return {
        spec.new_id: metadata[spec.old_id] if spec.old_id in metadata else metadata[spec.new_id]
        for spec in (*pending, *completed)
        if spec.old_id in metadata or spec.new_id in metadata
    }


def metadata_mismatches(expected, actual):
    """Identify missing or replaced Recorder identities."""
    return tuple(entity_id for entity_id, metadata_id in expected.items()
                 if actual.get(entity_id) != metadata_id)
