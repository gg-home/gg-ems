"""Preflight checks for the six legacy rolling statistics entities."""

from collections.abc import Collection, Mapping
from typing import Any

from .const import DOMAIN
from .statistics_specs import STATISTICS_SENSORS, StatisticsSpec


def statistics_transfer_plan(
    registry: Any, loaded_entities: Collection[str], entry_id: str
) -> tuple[StatisticsSpec, ...]:
    """Accept only the expected unloaded legacy YAML entries."""
    transfers = []
    missing = []
    errors = []
    existing = False
    for spec in STATISTICS_SENSORS:
        legacy_id = registry.async_get_entity_id(
            "sensor", "statistics", spec.legacy_unique_id
        )
        native_id = registry.async_get_entity_id("sensor", DOMAIN, spec.unique_id)
        if legacy_id is not None or native_id is not None:
            existing = True
        if legacy_id is not None:
            legacy = registry.async_get(legacy_id)
            if legacy_id != spec.entity_id:
                errors.append(f"Rename {legacy_id} to {spec.entity_id} in Home Assistant")
            elif (
                legacy is None or legacy.platform != "statistics"
                or legacy.unique_id != spec.legacy_unique_id
                or legacy.config_entry_id is not None
            ):
                errors.append(f"{legacy_id} is not the expected YAML statistics sensor")
            elif native_id is not None:
                errors.append(f"Native EMS identity already exists: {native_id}")
            elif legacy_id in loaded_entities:
                errors.append(f"Remove the YAML statistics sensor and restart: {legacy_id}")
            else:
                transfers.append(spec)
        elif native_id is not None:
            native = registry.async_get(native_id)
            if (native_id != spec.entity_id or native is None
                    or native.config_entry_id != entry_id):
                errors.append(f"Unexpected EMS statistics sensor identity: {native_id}")
        else:
            missing.append(spec.entity_id)

    if existing and missing:
        errors.append("Missing statistics sensor registry entries: " + ", ".join(missing))
    if errors:
        raise ValueError("; ".join(errors))
    return tuple(transfers)


def legacy_statistics_yaml_ids(config: Mapping[str, Any]) -> set[str]:
    """Find only these six statistics definitions in merged YAML packages."""
    keys = {spec.legacy_unique_id for spec in STATISTICS_SENSORS}
    return {
        item["unique_id"]
        for domain, items in config.items()
        if isinstance(domain, str) and domain.split(" ", 1)[0] == "sensor"
        and isinstance(items, list)
        for item in items
        if isinstance(item, Mapping)
        and item.get("platform") == "statistics"
        and isinstance(item.get("unique_id"), str)
        and item["unique_id"] in keys
    }
