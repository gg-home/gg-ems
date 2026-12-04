"""Native, event-driven calculation sensors for EMS."""

from collections.abc import Callable
from dataclasses import dataclass
import logging
import math

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import calculations as calc
from .const import (
    ACTIVITY_ENTITY_ID, BATTERY_SOC, DAY_TARGET_SOC, ENERGY_INTEGRATORS, FORECAST_FACTOR, MIN_SOC, NIGHT_TARGET,
    NIGHT_TARGET_SOC, OFFPEAK_WINDOW, PV_POWER, YESTERDAY_SENSORS, WEIGHTED_ESTIMATES,
    DAILY_COST, FINANCIAL_INTEGRATORS, CONF_OFFPEAK_PRICE_ENTITY, CONF_PEAK_PRICE_ENTITY,
)
from .energy import energy_integrator
from .devices import device_info
from .meters import meter_sensors
from .readings import Readings
from .rolling_statistics import statistics_sensor
from .statistics_specs import STATISTICS_SENSORS
from .device_specs import (
    BATTERY, CONSUMPTION, ECONOMICS, GRID, SOLAR, CONTROLLER,
)

_LOGGER = logging.getLogger(__name__)
TOTAL_CAPACITY = "input_number.ems_battery_total_capacity_kwh"
EMPTY_PERCENTAGE = "input_number.ems_battery_empty_percentage"
USABLE = "sensor.ems_battery_usable_capacity"
EXCLUDED = "sensor.ems_excluded_energy_yesterday"
PRE_PV = "sensor.ems_load_energy_non_pv_peak_pre_pv_7d_p90"
YESTERDAY_PV = "sensor.ems_load_energy_yesterday_pv_peak"
FORECAST = "sensor.solcast_pv_forecast_forecast_today"
PEAK_PRICE = "ems_config:peak_price"
OFFPEAK_PRICE = "ems_config:offpeak_price"
EVN_PEAK_ENERGY = "sensor.daily_energy_evn_peak"
EVN_OFFPEAK_ENERGY = "sensor.daily_energy_evn_offpeak"
GRID_POWER = "sensor.ss_grid_ct_power"
LOAD_POWER = "sensor.ss_load_power"
NONESSENTIAL = "sensor.non_essentials_power"
ESSENTIAL = "sensor.ems_essential_load_power"
GRID_RATE = "sensor.ems_grid_cost_rate"
REFERENCE_RATE = "sensor.ems_grid_reference_cost_rate"
REQUIRED_NIGHT = "sensor.ems_battery_night_charge_required_energy"
BATTERY_NEEDED = "sensor.ems_battery_energy_needed_today"
ESSENTIAL_ESTIMATE = "sensor.ems_essential_load_energy_pv_peak_7d_p90"
ESSENTIAL_CONSUMED = "sensor.ems_essential_load_energy_daily_pv_peak"
ESSENTIAL_REMAINING = "sensor.ems_essential_energy_remaining_pv_peak"
PV_REMAINING = "sensor.solcast_pv_forecast_forecast_remaining_today"
EXCLUDED_SOURCES = (
    "sensor.ecodan_heatpump_cooling_energy_consumption_yesterday",
    "sensor.yard0_pool_heatpump_energy_yesterday",
    "sensor.yard1_pool_pump_energy_yesterday",
)
PRICE_SOURCES = (PEAK_PRICE, OFFPEAK_PRICE, OFFPEAK_WINDOW)
MEASUREMENT = SensorStateClass.MEASUREMENT


@dataclass(frozen=True)
class SensorSpec:
    """Describe the inputs, calculation and metadata for a native sensor."""

    key: str
    name: str
    unit: str
    sources: tuple[str, ...]
    calculate: Callable[[Readings], float]
    device_key: str
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    icon: str | None = None
    entity_category: EntityCategory | None = None

    @property
    def entity_id(self) -> str:
        return f"sensor.ems_{self.key}"


def tariff_price(readings: Readings) -> float:
    """Select the tariff price for signed-power accounting."""
    entity = (
        readings.peak_price_entity
        if readings.is_state(OFFPEAK_WINDOW, "off")
        else readings.offpeak_price_entity
    )
    return readings.number_required(entity)


def night_target(readings: Readings) -> float:
    """Calculate today's target using the approved fixed fallbacks."""
    return calc.night_charge_target(
        readings.number(USABLE),
        readings.number(BATTERY_SOC),
        readings.number(YESTERDAY_PV) - readings.number(EXCLUDED),
        readings.number(PRE_PV),
        readings.number(FORECAST),
        NIGHT_TARGET_SOC,
        FORECAST_FACTOR,
        MIN_SOC,
    )


def last_period_energy(readings: Readings, source: str) -> float:
    """Expose the actual previous period, never a zero for missing source data."""
    value = readings.attribute(source, "last_period", default=math.nan)
    if not math.isfinite(value):
        raise ValueError(f"Previous-period energy unavailable: {source}")
    return value


def yesterday_calculation(source: str) -> Callable[[Readings], float]:
    """Bind each template replacement to its own utility meter."""
    return lambda readings: last_period_energy(readings, source)


def weighted_estimate_calculation(mean_source: str, max_source: str) -> Callable[[Readings], float]:
    """Bind the weighted estimate formula to its two statistics sources."""
    return lambda readings: calc.weighted_energy_estimate(
        readings.number(mean_source), readings.number(max_source)
    )


SENSORS = (
    SensorSpec(DAILY_COST.key, DAILY_COST.name, "€",
               (EVN_PEAK_ENERGY, EVN_OFFPEAK_ENERGY, PEAK_PRICE, OFFPEAK_PRICE),
               lambda r: calc.daily_grid_energy_cost(
                   r.number(EVN_PEAK_ENERGY),
                   r.number(EVN_OFFPEAK_ENERGY),
                   r.number_required(r.peak_price_entity),
                   r.number_required(r.offpeak_price_entity),
               ),
               device_key=ECONOMICS, device_class=SensorDeviceClass.MONETARY,
               state_class=SensorStateClass.TOTAL),
    *(SensorSpec(spec.key, spec.name, "kWh", (spec.mean_source, spec.max_source),
                 weighted_estimate_calculation(spec.mean_source, spec.max_source),
                 device_key=CONSUMPTION)
      for spec in WEIGHTED_ESTIMATES),
    *(SensorSpec(spec.key, spec.name, "kWh", (spec.source,),
                 yesterday_calculation(spec.source), device_key=CONSUMPTION)
      for spec in YESTERDAY_SENSORS),
    SensorSpec("excluded_energy_yesterday", "Excluded Energy Yesterday", "kWh",
               EXCLUDED_SOURCES, lambda r: sum(r.number(e) for e in EXCLUDED_SOURCES),
               device_key=CONSUMPTION, entity_category=EntityCategory.DIAGNOSTIC),
    SensorSpec("battery_usable_capacity", "Battery Usable Capacity", "kWh",
               (TOTAL_CAPACITY, EMPTY_PERCENTAGE),
               lambda r: calc.usable_capacity(r.number(TOTAL_CAPACITY), r.number(EMPTY_PERCENTAGE)),
               device_key=BATTERY),
    SensorSpec("battery_night_charge_target_soc", "Battery Night Charge Target SOC", "%",
               (USABLE, BATTERY_SOC, YESTERDAY_PV, EXCLUDED, PRE_PV, FORECAST),
               night_target, icon="mdi:battery-sync", device_key=BATTERY),
    SensorSpec("grid_cost_rate", "Grid Cost Rate", "€/h",
               (GRID_POWER, *PRICE_SOURCES),
               lambda r: r.number(GRID_POWER) / 1000 * tariff_price(r),
               state_class=MEASUREMENT, device_key=ECONOMICS),
    SensorSpec("grid_reference_cost_rate", "Grid Reference Cost Rate", "€/h",
               (LOAD_POWER, *PRICE_SOURCES),
               lambda r: r.number(LOAD_POWER) / 1000 * tariff_price(r),
               state_class=MEASUREMENT, device_key=ECONOMICS),
    SensorSpec("instant_savings_rate", "Instant Savings Rate", "€/h",
               (REFERENCE_RATE, GRID_RATE),
               lambda r: round(r.number(REFERENCE_RATE) - r.number(GRID_RATE), 10),
               state_class=MEASUREMENT, device_key=ECONOMICS),
    SensorSpec("battery_night_charge_required_energy", "Battery Night Charge Required Energy", "kWh",
               (BATTERY_SOC, NIGHT_TARGET),
               lambda r: calc.required_night_energy(r.number(BATTERY_SOC), r.number(NIGHT_TARGET)),
               device_key=BATTERY),
    SensorSpec("battery_night_charge_required_hours", "Battery Night Charge Required Hours", "h",
               (REQUIRED_NIGHT,), lambda r: calc.required_charge_hours(r.number(REQUIRED_NIGHT)),
               device_key=BATTERY),
    SensorSpec("house_power", "House Power", "W",
               (PV_POWER, GRID_POWER, "sensor.ss_battery_power"),
               lambda r: r.number(PV_POWER) + r.number(GRID_POWER)
               + max(r.number("sensor.ss_battery_power"), 0),
               device_key=CONSUMPTION, device_class=SensorDeviceClass.POWER,
               state_class=MEASUREMENT),
    SensorSpec("battery_energy_needed_today", "Battery Energy Needed Today", "kWh",
               (USABLE, BATTERY_SOC),
               lambda r: calc.battery_energy_needed(r.number(USABLE), r.number(BATTERY_SOC), DAY_TARGET_SOC),
               device_key=BATTERY),
    SensorSpec("essential_load_power", "Essential Load Power", "W",
               (LOAD_POWER, NONESSENTIAL),
               lambda r: calc.essential_load(r.number(LOAD_POWER), r.number(NONESSENTIAL)),
               device_key=CONSUMPTION, device_class=SensorDeviceClass.POWER,
               state_class=MEASUREMENT),
    SensorSpec("pv_surplus_power", "PV Surplus Power", "W",
               (PV_POWER, ESSENTIAL), lambda r: max(r.number(PV_POWER) - r.number(ESSENTIAL), 0),
               device_key=SOLAR, device_class=SensorDeviceClass.POWER,
               state_class=MEASUREMENT),
    SensorSpec("pv_available_load_power", "PV Available Load Power", "W",
               (PV_POWER, ESSENTIAL, NONESSENTIAL),
               lambda r: round(r.number(PV_POWER) - r.number(ESSENTIAL) - r.number(NONESSENTIAL)),
               device_key=SOLAR, device_class=SensorDeviceClass.POWER,
               state_class=MEASUREMENT),
    SensorSpec("essential_energy_remaining_pv_peak", "Essential Energy Remaining PV Peak", "kWh",
               (ESSENTIAL_ESTIMATE, ESSENTIAL_CONSUMED),
               lambda r: round(max(r.number(ESSENTIAL_ESTIMATE) - r.number(ESSENTIAL_CONSUMED), 0), 2),
               device_key=CONSUMPTION),
    SensorSpec("pv_discretionary_energy_remaining", "PV Discretionary Energy Remaining", "kWh",
               (PV_REMAINING, ESSENTIAL_REMAINING, BATTERY_NEEDED),
               lambda r: calc.discretionary_energy(
                   r.number(PV_REMAINING), r.number(ESSENTIAL_REMAINING), r.number(BATTERY_NEEDED)),
               state_class=MEASUREMENT, device_key=SOLAR),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create native EMS calculation and accumulated energy entities."""
    peak_price_entity = entry.options.get(
        CONF_PEAK_PRICE_ENTITY, entry.data[CONF_PEAK_PRICE_ENTITY]
    )
    offpeak_price_entity = entry.options.get(
        CONF_OFFPEAK_PRICE_ENTITY, entry.data[CONF_OFFPEAK_PRICE_ENTITY]
    )
    async_add_entities([
        EmsActivitySensor(),
        *(EmsSensor(spec, peak_price_entity, offpeak_price_entity) for spec in SENSORS),
        *(energy_integrator(spec) for spec in (*ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS)),
        *meter_sensors(hass),
    ])
    # Match the core statistics platform's update-before-add behavior.
    async_add_entities([statistics_sensor(spec) for spec in STATISTICS_SENSORS], True)


class EmsActivitySensor(SensorEntity):
    """Stable entity used to filter EMS messages in Home Assistant Activity."""

    entity_id = ACTIVITY_ENTITY_ID
    _attr_unique_id = "ems_activity"
    _attr_name = "EMS Activity"
    _attr_icon = "mdi:timeline-text-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_info = device_info(CONTROLLER)
    _attr_should_poll = False
    _attr_native_value = "Ready"


class EmsSensor(SensorEntity):
    """Calculate a sensor whenever one of its dependencies changes."""

    _attr_should_poll = False

    def __init__(
        self,
        spec: SensorSpec,
        peak_price_entity: str,
        offpeak_price_entity: str,
    ) -> None:
        self._spec = spec
        self._peak_price_entity = peak_price_entity
        self._offpeak_price_entity = offpeak_price_entity
        self._source_entities = tuple(
            peak_price_entity
            if source == PEAK_PRICE
            else offpeak_price_entity
            if source == OFFPEAK_PRICE
            else source
            for source in spec.sources
        )
        self.entity_id = spec.entity_id
        self._attr_unique_id = f"ems_{spec.key}"
        self._attr_name = f"EMS {spec.name}"
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_device_class = spec.device_class
        self._attr_state_class = spec.state_class
        self._attr_icon = spec.icon
        self._attr_device_info = device_info(spec.device_key)
        self._attr_entity_category = spec.entity_category

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, self._source_entities, self._source_changed
            )
        )
        self._recalculate()

    @callback
    def _source_changed(self, _event) -> None:
        self._recalculate()
        self.async_write_ha_state()

    @callback
    def _recalculate(self) -> None:
        try:
            self._attr_native_value = self._spec.calculate(
                Readings(self.hass, self._peak_price_entity, self._offpeak_price_entity)
            )
            self._attr_available = True
        except (ArithmeticError, ValueError) as err:
            self._attr_native_value = None
            self._attr_available = False
            _LOGGER.debug("Cannot calculate %s: %s", self.entity_id, err)
