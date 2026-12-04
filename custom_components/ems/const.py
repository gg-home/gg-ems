"""EMS entity specifications and fixed operating parameters."""

from dataclasses import dataclass

from .device_specs import CONSUMPTION, ECONOMICS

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
NIGHT_TARGET = "sensor.ems_battery_night_charge_target_soc"
EVN_SELECTOR = "select.daily_energy_evn"
PV_TARIFF_LABEL = "has_pv_tariffs"

CONF_PEAK_PRICE_ENTITY = "peak_price_entity"
CONF_OFFPEAK_PRICE_ENTITY = "offpeak_price_entity"
LEGACY_PEAK_PRICE_ENTITY = "input_number.energy_price_peak"
LEGACY_OFFPEAK_PRICE_ENTITY = "input_number.energy_price_offpeak"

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
    """Describe an accumulated energy or monetary sensor."""

    key: str
    name: str
    source: str
    device_key: str
    method: str = "trapezoidal"
    round_digits: int = 3
    unit_prefix: str | None = "k"
    max_sub_interval_minutes: int | None = 1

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
        CONSUMPTION,
    ),
    EnergyIntegratorSpec(
        "non_essential_load_energy", "EMS Non-Essential Load Energy",
        "sensor.non_essentials_power",
        CONSUMPTION,
    ),
)


@dataclass(frozen=True)
class YesterdayEnergySpec:
    """Describe a previous-period load sensor."""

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
        "load_energy_yesterday_non_pv_offpeak", "Load Energy Yesterday Non-PV Offpeak",
        "sensor.ems_load_energy_daily_non_pv_offpeak",
    ),
    YesterdayEnergySpec(
        "load_energy_yesterday_non_pv_peak", "Load Energy Yesterday Non-PV Peak",
        "sensor.ems_load_energy_daily_non_pv_peak",
    ),
    YesterdayEnergySpec(
        "load_energy_yesterday_non_pv_peak_pre_pv", "Load Energy Yesterday Non-PV Peak Pre-PV",
        "sensor.ems_load_energy_daily_non_pv_peak_pre_pv",
    ),
    YesterdayEnergySpec(
        "load_energy_yesterday_pv_peak", "Load Energy Yesterday PV Peak",
        "sensor.ems_load_energy_daily_pv_peak",
    ),
    YesterdayEnergySpec(
        "essential_load_energy_yesterday_pv_peak", "Essential Load Energy Yesterday PV Peak",
        "sensor.ems_essential_load_energy_daily_pv_peak",
    ),
)


@dataclass(frozen=True)
class WeightedEstimateSpec:
    """Describe a weighted P90 estimate and its two statistics sources."""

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
        "load_energy_non_pv_peak_pre_pv_7d_p90",
        "Load Energy Non-PV Peak Pre-PV 7d P90",
        "sensor.ems_load_energy_non_pv_peak_pre_pv_7d_mean",
        "sensor.ems_load_energy_non_pv_peak_pre_pv_7d_max",
    ),
    WeightedEstimateSpec(
        "essential_load_energy_pv_peak_7d_p90",
        "Essential Load Energy PV Peak 7d P90",
        "sensor.ems_essential_load_energy_pv_peak_7d_mean",
        "sensor.ems_essential_load_energy_pv_peak_7d_max",
    ),
)


FINANCIAL_INTEGRATORS = (
    EnergyIntegratorSpec(
        "energy_savings_lifetime", "EMS Energy Savings Lifetime",
        "sensor.ems_instant_savings_rate",
        ECONOMICS,
        method="left", round_digits=2, unit_prefix=None,
        max_sub_interval_minutes=None,
    ),
    EnergyIntegratorSpec(
        "grid_cost_lifetime", "EMS Grid Cost Lifetime",
        "sensor.ems_grid_cost_rate",
        ECONOMICS,
        method="left", round_digits=2, unit_prefix=None,
        max_sub_interval_minutes=None,
    ),
    EnergyIntegratorSpec(
        "grid_reference_cost_lifetime", "EMS Grid Reference Cost Lifetime",
        "sensor.ems_grid_reference_cost_rate",
        ECONOMICS,
        method="left", round_digits=2, unit_prefix=None,
        max_sub_interval_minutes=None,
    ),
)


@dataclass(frozen=True)
class DailyCostSpec:
    """Identity of the daily grid cost sensor."""

    key: str = "grid_cost_daily"
    name: str = "Grid Cost Daily"

    @property
    def unique_id(self) -> str:
        return f"ems_{self.key}"

    @property
    def entity_id(self) -> str:
        return f"sensor.{self.unique_id}"


DAILY_COST = DailyCostSpec()
