"""Pure calculations ported from the legacy YAML without optimization."""

from datetime import datetime, timedelta

from .const import (
    CHARGING_EFFICIENCY,
    FIXED_NIGHT_CAPACITY,
    MAX_CHARGE_POWER,
    PV_OFF_WATTS,
    PV_ON_WATTS,
    SUN_AZIMUTH_MAX,
    SUN_AZIMUTH_MIN,
    SUN_ELEVATION,
)


def usable_capacity(total: float, empty_percentage: float) -> float:
    """Return the legacy usable capacity."""
    return round(total * (100 - empty_percentage) / 100, 2)


def night_charge_target(
    capacity: float,
    current_soc: float,
    daytime_consumption: float,
    pre_pv_consumption: float,
    forecast: float,
    target_soc: float,
    forecast_factor: float,
    min_soc: float,
) -> float:
    """Preserve the original formula and the ordering of its branches."""
    target_energy = target_soc / 100 * capacity
    initial_energy = (
        target_energy + daytime_consumption + pre_pv_consumption
        - forecast * forecast_factor
    )
    calculated_soc = initial_energy / capacity * 100
    minimum_with_buffer = (min_soc / 100 + pre_pv_consumption / capacity) * 100
    if calculated_soc < minimum_with_buffer:
        return round(minimum_with_buffer, 1)
    if calculated_soc > 100:
        return 100
    if current_soc < calculated_soc:
        return round(calculated_soc, 1)
    return round(current_soc, 1)


def required_night_energy(current_soc: float, target_soc: float) -> float:
    """Keep the fixed legacy capacity and unverified efficiency for now."""
    delta = (target_soc - current_soc) / 100
    return delta * FIXED_NIGHT_CAPACITY / CHARGING_EFFICIENCY if delta > 0 else 0


def required_charge_hours(energy: float) -> float:
    """Return the informational charging duration."""
    return energy / MAX_CHARGE_POWER


def is_offpeak(now: datetime) -> bool:
    """Use local time and the Bulgarian DST-dependent tariff schedule."""
    summer = (now.dst() or timedelta()) > timedelta()
    start, end = (23, 7) if summer else (22, 6)
    return now.hour >= start or now.hour < end


def is_smart_charge_window(now: datetime) -> bool:
    """Keep the independent midnight-to-06:00 control window."""
    return now.hour < 6


def sun_in_window(elevation: float, azimuth: float) -> bool:
    """Check the legacy sun geometry."""
    return elevation >= SUN_ELEVATION and SUN_AZIMUTH_MIN <= azimuth <= SUN_AZIMUTH_MAX


def pv_window_state(current: bool, power: float, sun_valid: bool) -> bool:
    """Evaluate the hysteresis state machine when a trigger has matured."""
    if not current:
        return power > PV_ON_WATTS or sun_valid
    return not (not sun_valid and power < PV_OFF_WATTS)


def pv_tariff(pv: bool, offpeak: bool, azimuth: float) -> str:
    """Return exact legacy utility-meter option values, including typos."""
    if not offpeak and not pv and azimuth < 180:
        return "non_pv_peek_pre_pv"
    return {
        (True, False): "pv_peek",
        (False, False): "non_pv_peek",
        (True, True): "pv_offpeek",
        (False, True): "non_pv_offpeek",
    }[(pv, offpeak)]


def essential_load(load: float, nonessential: float) -> float:
    """Return nonnegative essential power."""
    return max(load - nonessential, 0)


def battery_energy_needed(capacity: float, soc: float, target: float) -> float:
    """Return the remaining target battery energy."""
    return round(max((target / 100 - soc / 100) * capacity, 0), 2)


def discretionary_energy(forecast: float, essential: float, battery: float) -> float:
    """Return the remaining discretionary energy."""
    return round(max(forecast - essential - battery, 0), 2)


def weighted_energy_estimate(mean: float, maximum: float) -> float:
    """Preserve the legacy P90-named heuristic, not a statistical percentile."""
    return round(mean * 0.7 + maximum * 0.3, 2)


def daily_grid_energy_cost(
    peak_energy: float, offpeak_energy: float, peak_price: float, offpeak_price: float
) -> float:
    """Preserve the daily tariff-weighted monetary total."""
    return round(peak_energy * peak_price + offpeak_energy * offpeak_price, 2)
