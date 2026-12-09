"""Numeric battery settings and migration from previously selected helpers."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class BatterySetting:
    """Describe a numeric battery configuration field."""

    key: str
    source: str
    legacy_key: str
    legacy_entity: str
    minimum: float
    maximum: float
    step: float
    unit: str

    def validate(self, value: object) -> float:
        """Validate a numeric value without falling back to an invented value."""
        try:
            if isinstance(value, bool):
                raise ValueError
            number = float(value)
        except (TypeError, ValueError) as err:
            raise ValueError(f"Invalid battery setting: {self.key}") from err
        if not math.isfinite(number) or not self.minimum <= number <= self.maximum:
            raise ValueError(f"Invalid battery setting: {self.key}")
        return number


BATTERY_SETTINGS = (
    BatterySetting(
        "battery_total_capacity", "ems_config:battery_total_capacity",
        "battery_total_capacity_entity", "input_number.ems_battery_total_capacity_kwh",
        1, 100, 0.01, "kWh",
    ),
    BatterySetting(
        "battery_empty_percentage", "ems_config:battery_empty_percentage",
        "battery_empty_percentage_entity", "input_number.ems_battery_empty_percentage",
        0, 50, 1, "%",
    ),
)


def resolve_battery_settings(
    values: Mapping[str, object], read_legacy: Callable[[str], object]
) -> dict[str, float]:
    """Prefer saved numbers; otherwise read the previously selected helpers."""
    result = {}
    for setting in BATTERY_SETTINGS:
        if setting.key in values:
            raw = values[setting.key]
        else:
            entity_id = values.get(setting.legacy_key, setting.legacy_entity)
            raw = read_legacy(entity_id)
        result[setting.key] = setting.validate(raw)
    return result
