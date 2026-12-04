"""Settings for the six rolling EMS statistics."""

from dataclasses import dataclass

from .device_specs import CONSUMPTION


@dataclass(frozen=True)
class StatisticsSpec:
    """Describe a rolling statistics sensor."""

    key: str
    name: str
    source: str
    characteristic: str
    max_age_days: int
    device_key: str

    @property
    def unique_id(self) -> str:
        return f"ems_{self.key}"

    @property
    def entity_id(self) -> str:
        return f"sensor.{self.unique_id}"


STATISTICS_SENSORS = (
    StatisticsSpec(
        "load_energy_non_pv_peak_pre_pv_7d_max", "EMS Load Energy Non-PV Peak Pre-PV 7d Max",
        "sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv", "value_max", 7, CONSUMPTION,
    ),
    StatisticsSpec(
        "load_energy_non_pv_peak_pre_pv_7d_mean", "EMS Load Energy Non-PV Peak Pre-PV 7d Mean",
        "sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv", "mean", 7, CONSUMPTION,
    ),
    StatisticsSpec(
        "essential_load_energy_pv_peak_7d_max", "EMS Essential Load Energy PV Peak 7d Max",
        "sensor.ems_essential_load_energy_yesterday_pv_peak", "value_max", 7, CONSUMPTION,
    ),
    StatisticsSpec(
        "essential_load_energy_pv_peak_7d_mean", "EMS Essential Load Energy PV Peak 7d Mean",
        "sensor.ems_essential_load_energy_yesterday_pv_peak", "mean", 7, CONSUMPTION,
    ),
    StatisticsSpec(
        "load_energy_non_pv_peak_pre_pv_3d_max", "EMS Load Energy Non-PV Peak Pre-PV 3d Max",
        "sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv", "value_max", 3, CONSUMPTION,
    ),
    StatisticsSpec(
        "load_energy_pv_peak_3d_mean", "EMS Load Energy PV Peak 3d Mean",
        "sensor.ems_load_energy_daily_pv_peak", "mean", 3, CONSUMPTION,
    ),
)
