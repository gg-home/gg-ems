"""Pure preflight rules for the instance-specific grid utility meter migration."""

from dataclasses import dataclass
from datetime import timedelta

from .const import DOMAIN
from .meter_specs import GRID_METER_ENTITIES, TARIFF_NAMES


@dataclass(frozen=True)
class GridRenameSpec:
    old_id: str
    new_id: str
    new_unique_id: str
    domain: str
    name: str


def grid_rename_specs(legacy):
    """Build the mapping from this installation's saved configuration."""
    keys = {
        None: "grid_tariff_selector_entity",
        "peak": "grid_peak_energy_entity",
        "offpeak": "grid_offpeak_energy_entity",
    }
    specs = tuple(
        GridRenameSpec(
            legacy[keys[spec.tariff]], spec.entity_id, spec.unique_id, spec.domain,
            f"{spec.meter.name} {TARIFF_NAMES[spec.tariff]}" if spec.tariff else spec.meter.name,
        )
        for spec in GRID_METER_ENTITIES
    )
    if len({spec.old_id for spec in specs}) != len(specs) or any(
        not spec.old_id.startswith(f"{spec.domain}.") for spec in specs
    ):
        raise ValueError("Grid migration: invalid or duplicate original entity IDs")
    return specs


def validate_meter_configuration(settings):
    """Accept only settings equivalent to the native daily grid meter."""
    if (settings.get("cycle") != "daily"
            or settings.get("offset", 0) not in (0, timedelta(0))
            or settings.get("cron")
            or settings.get("delta_values", False)
            or settings.get("net_consumption", False)
):
        raise ValueError("Grid migration: original meter settings differ from the native "
                         "daily cumulative meter; manual review required")
    return {
        "periodically_resetting": bool(settings.get("periodically_resetting", True)),
        "always_available": bool(settings.get("always_available", False)),
    }


def plan_grid_transfer(specs, registry_ids, registry, states, loaded_entities, entry_id):
    """Refuse collisions or loaded entities; support retry after a partial transfer."""
    pending, completed = [], []
    for spec in specs:
        old = registry.async_get(spec.old_id)
        new = registry.async_get(spec.new_id)
        native_id = registry.async_get_entity_id(spec.domain, DOMAIN, spec.new_unique_id)
        expected_uuid = registry_ids[spec.old_id]
        if spec.old_id == spec.new_id:
            new = old
        if (new is not None and new.id == expected_uuid and new.platform == DOMAIN
                and new.config_entry_id == entry_id and native_id == spec.new_id
                and spec.new_id not in loaded_entities
                and (spec.old_id == spec.new_id or old is None)):
            completed.append(spec)
        elif (old is not None and old.id == expected_uuid
              and spec.old_id not in loaded_entities
              and (spec.old_id == spec.new_id or
                   (new is None and states.async_available(spec.new_id)))
              and ((old.platform == "utility_meter" and native_id is None)
                   or (old.platform == DOMAIN and old.config_entry_id == entry_id
                       and native_id == spec.old_id))):
            pending.append(spec)
        else:
            raise ValueError(f"Grid migration: original identity missing, loaded or destination "
                             f"occupied: {spec.old_id} -> {spec.new_id}")
    return tuple(pending), tuple(completed)
