"""Legacy EMS inputs and fixed parameters for the initial migration."""

from dataclasses import dataclass

DOMAIN = "ems"
ACTIVITY_ENTITY_ID = "sensor.ems_activity"
SEASON_MODE_ENTITY_ID = "select.ems_season_mode"
SEASON_MODES = ("Winter", "Summer")
OFFPEAK_WINDOW = "binary_sensor.ems_grid_offpeak_window"
PV_WINDOW = "binary_sensor.ems_pv_hours_window"
PV_POWER = "sensor.ss_pv_power"
SUN = "sun.sun"
BATTERY_SOC = "sensor.ss_battery_soc"
GRID_CHARGE_SWITCH = "switch.ss_grid_charge_enabled"
CHARGE_MODE = "select.ss_prog1_charge"
CHARGE_CAPACITY = "number.ss_prog1_capacity"
NIGHT_TARGET = "sensor.ems_battery_night_charge_today"
EVN_SELECTOR = "select.daily_energy_evn"
PV_TARIFF_LABEL = "has_pv_tariffs"

NIGHT_TARGET_SOC = 90.0
DAY_TARGET_SOC = 100.0
MIN_SOC = 15.0
FORECAST_FACTOR = 1.0
FIXED_NIGHT_CAPACITY = 27.49
CHARGING_EFFICIENCY = 0.92
MAX_CHARGE_POWER = 5.0

PV_ON_WATTS = 1000
PV_OFF_WATTS = 800
PV_POWER_DELAY = 300
SUN_DELAY = 120
SUN_ELEVATION = 10
SUN_AZIMUTH_MIN = 100
SUN_AZIMUTH_MAX = 270


@dataclass(frozen=True)
class EnergyIntegratorSpec:
    """Describe an accumulated energy sensor and its original YAML identity."""

    key: str
    name: str
    source: str

    @property
    def unique_id(self) -> str:
        return f"ems_{self.key}"

    @property
    def entity_id(self) -> str:
        return f"sensor.{self.unique_id}"


ENERGY_INTEGRATORS = (
    EnergyIntegratorSpec(
        "essential_load_energy", "EMS Essential Load Energy",
        "sensor.ems_essential_load_power",
    ),
    EnergyIntegratorSpec(
        "non_essential_load_energy", "EMS Non-Essential Load Energy",
        "sensor.non_essentials_power",
    ),
)


@dataclass(frozen=True)
class YesterdayEnergySpec:
    """Describe a previous-period load sensor and its original template identity."""

    key: str
    name: str
    source: str

    @property
    def unique_id(self) -> str:
        return f"ems_{self.key}"

    @property
    def entity_id(self) -> str:
        return f"sensor.{self.unique_id}"


YESTERDAY_SENSORS = (
    YesterdayEnergySpec(
        "load_energy_yesterday_non_pv_offpeek", "Load Energy Yesterday non_pv_offpeek",
        "sensor.ems_load_energy_daily_non_pv_offpeek",
    ),
    YesterdayEnergySpec(
        "load_energy_yesterday_non_pv_peek", "Load Energy Yesterday non_pv_peek",
        "sensor.ems_load_energy_daily_non_pv_peek",
    ),
    YesterdayEnergySpec(
        "load_energy_yesterday_non_pv_peek_pre_pv", "Load Energy Yesterday non_pv_peek_pre_pv",
        "sensor.ems_load_energy_daily_non_pv_peek_pre_pv",
    ),
    YesterdayEnergySpec(
        "load_energy_yesterday_pv_peek", "Load Energy Yesterday pv_peek",
        "sensor.ems_load_energy_daily_pv_peek",
    ),
    YesterdayEnergySpec(
        "essential_load_energy_yesterday_pv_peek", "Essential Load Energy Yesterday pv_peek",
        "sensor.ems_essential_load_energy_daily_pv_peek",
    ),
)


@dataclass(frozen=True)
class WeightedEstimateSpec:
    """Describe a legacy P90 estimate and its two statistics sources."""

    key: str
    name: str
    mean_source: str
    max_source: str

    @property
    def unique_id(self) -> str:
        return f"ems_{self.key}"

    @property
    def entity_id(self) -> str:
        return f"sensor.{self.unique_id}"


WEIGHTED_ESTIMATES = (
    WeightedEstimateSpec(
        "load_energy_non_pv_peek_pre_pv_7d_p90",
        "Load Energy non_pv_peek_pre_pv 7d P90",
        "sensor.ems_load_energy_non_pv_peek_pre_pv_7d_mean",
        "sensor.ems_load_energy_non_pv_peek_pre_pv_7d_max",
    ),
    WeightedEstimateSpec(
        "essential_load_energy_pv_peek_7d_p90",
        "Essential Load Energy pv_peek 7d P90",
        "sensor.ems_essential_load_energy_pv_peek_7d_mean",
        "sensor.ems_essential_load_energy_pv_peek_7d_max",
    ),
)
