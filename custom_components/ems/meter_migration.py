"""Pure preflight checks for utility meter ownership transfer."""

from collections.abc import Collection, Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from .const import DOMAIN
from .meter_specs import METERS, METER_ENTITIES, MeterEntitySpec


def meter_transfer_plan(registry: Any, loaded: Collection[str], entry_id: str) -> tuple[MeterEntitySpec, ...]:
    """Validate all 19 identities before changing any registry entry."""
    transfers = []
    missing = []
    errors = []
    existing = False
    for spec in METER_ENTITIES:
        old_id = registry.async_get_entity_id(
            spec.domain, "utility_meter", spec.legacy_unique_id
        )
        native_id = registry.async_get_entity_id(spec.domain, DOMAIN, spec.unique_id)
        if old_id is not None or native_id is not None:
            existing = True
        if old_id is not None:
            legacy = registry.async_get(old_id)
            if old_id != spec.entity_id:
                errors.append(f"Rename {old_id} to {spec.entity_id} in Home Assistant")
            elif (legacy is None or legacy.platform != "utility_meter"
                  or legacy.unique_id != spec.legacy_unique_id
                  or legacy.config_entry_id is not None):
                errors.append(f"{old_id} is not the expected YAML utility meter")
            elif native_id is not None:
                errors.append(f"Native EMS identity already exists: {native_id}")
            elif old_id in loaded:
                errors.append(f"Remove the YAML meter and restart: {old_id}")
            else:
                transfers.append(spec)
        elif native_id is not None:
            native = registry.async_get(native_id)
            if native_id != spec.entity_id or native.config_entry_id != entry_id:
                errors.append(f"Unexpected EMS utility meter identity: {native_id}")
        else:
            missing.append(spec.entity_id)

    # A partial set is not a fresh installation. Do not initialize missing counters.
    if existing and missing:
        errors.append("Missing utility meter registry entries: " + ", ".join(missing))
    if errors:
        raise ValueError("; ".join(errors))
    return tuple(transfers)


def legacy_meter_yaml_keys(config: Mapping[str, Any]) -> set[str]:
    """Reject the four original YAML groups even if their YAML keys were renamed."""
    keys = {meter.key for meter in METERS}
    return {
        str(key)
        for domain, groups in config.items()
        if isinstance(domain, str) and domain.split(" ", 1)[0] == "utility_meter"
        and isinstance(groups, Mapping)
        for key, value in groups.items()
        if key in keys or key in {f"ems_{name}" for name in keys}
        or (isinstance(value, Mapping) and value.get("unique_id") in keys)
    }


def valid_meter_restore(data: Any) -> bool:
    """Require the state fields the native UtilityMeterSensor restores."""
    if (data is None or data.last_reset is None
            or data.status not in ("collecting", "paused")):
        return False
    try:
        current = Decimal(str(data.native_value))
        previous = Decimal(str(data.last_period))
        values = [current, previous]
        if data.last_valid_state is not None:
            values.append(Decimal(str(data.last_valid_state)))
        if not all(value.is_finite() for value in values):
            return False
        if data.native_unit_of_measurement == "kWh":
            return True

        # A tariff that has not collected energy can legitimately be paused
        # at zero after a daily reset, without a source unit or last reading.
        # Preserve its original payload; core derives the unit on collection.
        return (
            data.native_unit_of_measurement is None
            and data.status == "paused"
            and current == 0
            and previous == 0
            and data.last_valid_state is None
        )
    except (InvalidOperation, TypeError, ValueError):
        return False
