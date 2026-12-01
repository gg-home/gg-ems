"""Original YAML settings for the six rolling EMS statistics."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StatisticsSpec:
    """Describe a rolling statistics sensor and its legacy registry identity."""

    key: str
    name: str
    source: str
    characteristic: str
    max_age_days: int
    legacy_unique_id: str

    @property
    def unique_id(self) -> str:
        return f"ems_{self.key}"

    @property
    def entity_id(self) -> str:
        return f"sensor.{self.unique_id}"


STATISTICS_SENSORS = (
    StatisticsSpec(
        "load_energy_non_pv_peek_pre_pv_7d_max", "EMS Load Energy non_pv_peek_pre_pv 7d Max",
        "sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv", "value_max", 7,
        "load_energy_non_pv_peek_pre_pv_7d_max",
    ),
    StatisticsSpec(
        "load_energy_non_pv_peek_pre_pv_7d_mean", "EMS Load Energy non_pv_peek_pre_pv 7d Mean",
        "sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv", "mean", 7,
        "load_energy_non_pv_peek_pre_pv_7d_mean",
    ),
    StatisticsSpec(
        "essential_load_energy_pv_peek_7d_max", "EMS Essential Load Energy pv_peek 7d Max",
        "sensor.ems_essential_load_energy_yesterday_pv_peek", "value_max", 7,
        "essential_load_energy_pv_peek_7d_max",
    ),
    StatisticsSpec(
        "essential_load_energy_pv_peek_7d_mean", "EMS Essential Load Energy pv_peek 7d Mean",
        "sensor.ems_essential_load_energy_yesterday_pv_peek", "mean", 7,
        "essential_load_energy_pv_peek_7d_mean",
    ),
    StatisticsSpec(
        "load_energy_non_pv_peek_pre_pv_3d_max", "EMS Load Energy non_pv_peek_pre_pv 3d Max",
        "sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv", "value_max", 3,
        "load_energy_non_pv_peek_pre_pv_3d_max",
    ),
    StatisticsSpec(
        "load_energy_pv_peek_3d_mean", "EMS Load Energy pv_peek 3d Mean",
        "sensor.ems_load_energy_daily_pv_peek", "mean", 3,
        "load_energy_daily_pv_peek_3d_mean",
    ),
)
