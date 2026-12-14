"""The EMS daily meter groups and entity specifications."""

from dataclasses import dataclass, replace

from .device_specs import CONSUMPTION, GRID, SOLAR
from .tariffs import TariffPlan

PV_TARIFFS = (
    "pv_peak", "pv_offpeak", "non_pv_peak", "non_pv_peak_pre_pv", "non_pv_offpeak",
)


@dataclass(frozen=True)
class MeterSpec:
    key: str
    name: str
    source: str
    device_key: str
    tariffs: tuple[str, ...] = ()

    @property
    def native_key(self) -> str:
        return f"ems_{self.key}"

    @property
    def selector_id(self) -> str | None:
        return f"select.{self.native_key}" if self.tariffs else None


@dataclass(frozen=True)
class MeterEntitySpec:
    meter: MeterSpec
    domain: str
    object_id: str
    tariff: str | None = None

    @property
    def unique_id(self) -> str:
        return f"ems_{self.object_id}"

    @property
    def entity_id(self) -> str:
        return f"{self.domain}.{self.unique_id}"


GRID_TARIFFS = ("peak", "offpeak")
GRID_METER = MeterSpec("grid_energy_daily", "EMS Grid Energy Daily",
                       "ems_config:total_grid_import_energy", GRID, GRID_TARIFFS)
GRID_TARIFF_SELECTOR = GRID_METER.selector_id

METERS = (
    MeterSpec("pv_energy_daily", "EMS PV Energy Daily",
              "ems_config:pv_daily_energy", SOLAR),
    MeterSpec("load_energy_daily", "EMS Load Energy Daily",
              "ems_config:total_load_energy", CONSUMPTION, PV_TARIFFS),
    MeterSpec("essential_load_energy_daily", "EMS Essential Load Energy Daily",
              "sensor.ems_essential_load_energy", CONSUMPTION, PV_TARIFFS),
    MeterSpec("non_essential_load_energy_daily", "EMS Non-Essential Load Energy Daily",
              "sensor.ems_non_essential_load_energy", CONSUMPTION, PV_TARIFFS),
    GRID_METER,
)


def meter_entities(meter: MeterSpec) -> tuple[MeterEntitySpec, ...]:
    """Build the native sensor and selector identities for a meter."""
    if not meter.tariffs:
        return (MeterEntitySpec(meter, "sensor", meter.key),)
    return (
        MeterEntitySpec(meter, "select", meter.key),
        *(MeterEntitySpec(meter, "sensor", f"{meter.key}_{tariff}", tariff) for tariff in meter.tariffs),
    )


METER_ENTITIES = tuple(entity for meter in METERS for entity in meter_entities(meter))
METER_SELECTORS = tuple(meter.selector_id for meter in METERS if meter.tariffs == PV_TARIFFS)
GRID_METER_ENTITIES = meter_entities(GRID_METER)


def configured_meters(plan: TariffPlan) -> tuple[MeterSpec, ...]:
    """Keep every grid meter identity, including retired tariffs for history."""
    return (*METERS[:-1], replace(GRID_METER, tariffs=tuple(t.id for t in plan.tariffs)))


def configured_meter_entities(plan: TariffPlan) -> tuple[MeterEntitySpec, ...]:
    return tuple(spec for meter in configured_meters(plan) for spec in meter_entities(meter))


TARIFF_NAMES = {
    "peak": "Peak",
    "offpeak": "Offpeak",
    "pv_peak": "PV Peak",
    "pv_offpeak": "PV Offpeak",
    "non_pv_peak": "Non-PV Peak",
    "non_pv_peak_pre_pv": "Non-PV Peak Pre-PV",
    "non_pv_offpeak": "Non-PV Offpeak",
}
