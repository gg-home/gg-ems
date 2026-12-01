"""Preflight checks for native EMS entity ID migration conflicts."""

from collections.abc import Collection, Iterable, Mapping
from decimal import Decimal, InvalidOperation
from typing import Any
from typing import TYPE_CHECKING, TypeVar

from .const import (
    DOMAIN, ENERGY_INTEGRATORS, YESTERDAY_SENSORS, EnergyIntegratorSpec,
    YesterdayEnergySpec, WeightedEstimateSpec, WEIGHTED_ESTIMATES,
    DAILY_COST, FINANCIAL_INTEGRATORS, DailyCostSpec,
)

if TYPE_CHECKING:
    from homeassistant.core import StateMachine
    from homeassistant.helpers.entity_registry import EntityRegistry


def entity_id_conflicts(
    entity_ids: Iterable[str],
    registry: "EntityRegistry",
    states: "StateMachine",
) -> str | None:
    """Report every occupied ID and renamed native entity in one setup error."""
    occupied = []
    renamed = []
    for entity_id in entity_ids:
        domain, object_id = entity_id.split(".", 1)
        registered_id = registry.async_get_entity_id(domain, DOMAIN, object_id)
        if registered_id is not None and registered_id != entity_id:
            renamed.append(f"{registered_id} -> {entity_id}")

        existing = registry.async_get(entity_id)
        if (existing is not None and existing.platform != DOMAIN) or (
            existing is None and states.get(entity_id) is not None
        ):
            occupied.append(entity_id)

    messages = []
    if occupied:
        messages.append(
            "Legacy entity IDs still occupied (remove only obsolete registry "
            "entries after replacing the legacy YAML): " + ", ".join(occupied)
        )
    if renamed:
        messages.append(
            "Restore native EMS entity IDs (rename, do not delete): "
            + ", ".join(renamed)
        )
    return "; ".join(messages) if messages else None


def energy_transfer_plan(
    registry: "EntityRegistry", loaded_entities: Collection[str],
    specs: tuple[EnergyIntegratorSpec, ...] = ENERGY_INTEGRATORS,
    entry_id: str | None = None,
) -> tuple[EnergyIntegratorSpec, ...]:
    """Identify only expected YAML integrators eligible for handover.

    Never take over an active entity, a UI helper, or a different integration.
    The original registry entries must not have been deleted.
    """
    transfers = []
    errors = []
    missing = []
    existing = False
    for spec in specs:
        legacy_id = registry.async_get_entity_id("sensor", "integration", spec.legacy_unique_id)
        native_id = registry.async_get_entity_id("sensor", DOMAIN, spec.unique_id)
        if legacy_id is not None or native_id is not None:
            existing = True
        if legacy_id is None:
            if native_id is None:
                missing.append(spec.entity_id)
            elif entry_id is not None:
                native = registry.async_get(native_id)
                if (native_id != spec.entity_id or native is None
                        or native.config_entry_id != entry_id):
                    errors.append(f"Unexpected EMS integrator identity: {native_id}")
            continue
        if legacy_id != spec.entity_id:
            errors.append(f"Rename {legacy_id} to {spec.entity_id} in Home Assistant")
            continue
        legacy = registry.async_get(legacy_id)
        if (
            legacy is None or legacy.platform != "integration"
            or legacy.unique_id != spec.legacy_unique_id or legacy.config_entry_id is not None
        ):
            errors.append(f"{legacy_id} is not the expected legacy YAML integrator")
            continue
        if native_id is not None:
            errors.append(f"Native EMS identity already exists: {native_id}")
            continue
        if legacy_id in loaded_entities:
            errors.append(f"Remove the YAML definition and restart: {legacy_id}")
            continue
        transfers.append(spec)
    if entry_id is not None and existing and missing:
        errors.append("Missing financial integrator registry entries: " + ", ".join(missing))
    if errors:
        raise ValueError("; ".join(errors))
    return tuple(transfers)


def legacy_energy_yaml_ids(
    config: Mapping[str, Any], specs: tuple[EnergyIntegratorSpec, ...] = ENERGY_INTEGRATORS
) -> set[str]:
    """Find the legacy integrators even in merged packages or named sensor blocks."""
    keys = {spec.legacy_unique_id for spec in specs}
    return {
        item["unique_id"]
        for domain, items in config.items()
        if isinstance(domain, str) and domain.split(" ", 1)[0] == "sensor"
        and isinstance(items, list)
        for item in items
        if isinstance(item, Mapping)
        and item.get("platform") == "integration"
        and isinstance(item.get("unique_id"), str)
        and item["unique_id"] in keys
    }


def valid_energy_restore(data: Any, source: str, unit: str = "kWh") -> bool:
    """Check that the legacy integrator can restore its numeric total."""
    if (
        data is None or data.native_unit_of_measurement != unit
        or data.source_entity != source
    ):
        return False
    try:
        # Match the core IntegrationSensor restore behavior.
        value = Decimal(str(data.native_value or data.last_valid_state))
        last_valid = Decimal(str(data.last_valid_state))
    except (InvalidOperation, TypeError, ValueError):
        return False
    return value.is_finite() and last_valid.is_finite()


TemplateSpec = TypeVar("TemplateSpec", YesterdayEnergySpec, WeightedEstimateSpec, DailyCostSpec)


def template_transfer_plan(
    registry: "EntityRegistry", loaded_entities: Collection[str], entry_id: str,
    specs: tuple[TemplateSpec, ...], group: str,
) -> tuple[TemplateSpec, ...]:
    """Validate identities of a specific group of renamed, unloaded YAML templates."""
    transfers = []
    missing = []
    errors = []
    existing = False
    for spec in specs:
        legacy_id = registry.async_get_entity_id("sensor", "template", spec.key)
        native_id = registry.async_get_entity_id("sensor", DOMAIN, spec.unique_id)
        if legacy_id is not None or native_id is not None:
            existing = True
        if legacy_id is not None:
            legacy = registry.async_get(legacy_id)
            if legacy_id != spec.entity_id:
                errors.append(f"Rename {legacy_id} to {spec.entity_id} in Home Assistant")
            elif (
                legacy is None or legacy.platform != "template"
                or legacy.unique_id != spec.key or legacy.config_entry_id is not None
            ):
                errors.append(f"{legacy_id} is not the expected YAML template sensor")
            elif native_id is not None:
                errors.append(f"Native EMS identity already exists: {native_id}")
            elif legacy_id in loaded_entities:
                errors.append(f"Remove the YAML template and restart: {legacy_id}")
            else:
                transfers.append(spec)
        elif native_id is not None:
            native = registry.async_get(native_id)
            if (native_id != spec.entity_id or native is None
                    or native.config_entry_id != entry_id):
                errors.append(f"Unexpected EMS {group} sensor identity: {native_id}")
        else:
            missing.append(spec.entity_id)

    if existing and missing:
        errors.append(f"Missing {group} sensor registry entries: " + ", ".join(missing))
    if errors:
        raise ValueError("; ".join(errors))
    return tuple(transfers)


def legacy_template_yaml_ids(
    config: Mapping[str, Any], specs: tuple[TemplateSpec, ...]
) -> set[str]:
    """Find only the requested legacy templates in merged configuration."""
    keys = {spec.key for spec in specs}
    return {
        item["unique_id"]
        for domain, blocks in config.items()
        if isinstance(domain, str) and domain.split(" ", 1)[0] == "template"
        and isinstance(blocks, list)
        for block in blocks
        if isinstance(block, Mapping) and isinstance(block.get("sensor"), list)
        for item in block["sensor"]
        if isinstance(item, Mapping)
        and isinstance(item.get("unique_id"), str)
        and item["unique_id"] in keys
    }


def yesterday_transfer_plan(
    registry: "EntityRegistry", loaded_entities: Collection[str], entry_id: str
) -> tuple[YesterdayEnergySpec, ...]:
    """Validate the five legacy yesterday templates."""
    return template_transfer_plan(registry, loaded_entities, entry_id, YESTERDAY_SENSORS, "yesterday")


def legacy_yesterday_yaml_ids(config: Mapping[str, Any]) -> set[str]:
    """Find only the five yesterday templates."""
    return legacy_template_yaml_ids(config, YESTERDAY_SENSORS)


def weighted_estimate_transfer_plan(
    registry: "EntityRegistry", loaded_entities: Collection[str], entry_id: str
) -> tuple[WeightedEstimateSpec, ...]:
    """Validate the two legacy weighted estimate templates."""
    return template_transfer_plan(registry, loaded_entities, entry_id, WEIGHTED_ESTIMATES, "P90")


def legacy_weighted_estimate_yaml_ids(config: Mapping[str, Any]) -> set[str]:
    """Find only the two weighted estimate templates."""
    return legacy_template_yaml_ids(config, WEIGHTED_ESTIMATES)


def financial_transfer_plan(
    registry: "EntityRegistry", loaded_entities: Collection[str], entry_id: str
) -> tuple[EnergyIntegratorSpec, ...]:
    """Validate all three lifetime monetary counters as a group."""
    return energy_transfer_plan(registry, loaded_entities, FINANCIAL_INTEGRATORS, entry_id)


def daily_cost_transfer_plan(
    registry: "EntityRegistry", loaded_entities: Collection[str], entry_id: str
) -> tuple[DailyCostSpec, ...]:
    """Validate the daily cost template's original registry identity."""
    return template_transfer_plan(registry, loaded_entities, entry_id, (DAILY_COST,), "daily cost")


def transfer_integrator_entry(
    registry: "EntityRegistry", spec: EnergyIntegratorSpec, entry_id: str
) -> None:
    """Transfer a preflight-validated integrator without changing an unchanged unique ID."""
    # Core checks new_unique_id against the old platform's registry index.
    # Passing the same ID explicitly conflicts with the entry itself.
    if spec.legacy_unique_id == spec.unique_id:
        registry.async_update_entity_platform(
            spec.entity_id, DOMAIN, new_config_entry_id=entry_id,
        )
    else:
        registry.async_update_entity_platform(
            spec.entity_id, DOMAIN, new_config_entry_id=entry_id,
            new_unique_id=spec.unique_id,
        )
