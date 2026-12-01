"""The four EMS daily meter groups and their original YAML identities."""

from dataclasses import dataclass

PV_TARIFFS = (
    "pv_peek", "pv_offpeek", "non_pv_peek", "non_pv_peek_pre_pv", "non_pv_offpeek",
)


@dataclass(frozen=True)
class MeterSpec:
    key: str
    name: str
    source: str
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
    legacy_unique_id: str
    object_id: str
    tariff: str | None = None

    @property
    def unique_id(self) -> str:
        return f"ems_{self.object_id}"

    @property
    def entity_id(self) -> str:
        return f"{self.domain}.{self.unique_id}"


METERS = (
    MeterSpec("pv_energy_production_daily", "EMS PV Energy Production Daily",
              "sensor.ss_day_pv_energy"),
    MeterSpec("load_energy_daily", "EMS Load Energy Daily",
              "sensor.ss_total_load_energy", PV_TARIFFS),
    MeterSpec("essential_load_energy_daily", "EMS Essential Load Energy Daily",
              "sensor.ems_essential_load_energy", PV_TARIFFS),
    MeterSpec("non_essential_load_energy_daily", "EMS Non-Essential Load Energy Daily",
              "sensor.ems_non_essential_load_energy", PV_TARIFFS),
)


def meter_entities(meter: MeterSpec) -> tuple[MeterEntitySpec, ...]:
    """Mirror Home Assistant's YAML unique ID convention."""
    if not meter.tariffs:
        return (MeterEntitySpec(meter, "sensor", f"{meter.key}_single_tariff", meter.key),)
    return (
        MeterEntitySpec(meter, "select", meter.key, meter.key),
        *(MeterEntitySpec(meter, "sensor", f"{meter.key}_{tariff}",
                          f"{meter.key}_{tariff}", tariff) for tariff in meter.tariffs),
    )


METER_ENTITIES = tuple(entity for meter in METERS for entity in meter_entities(meter))
METER_SELECTORS = tuple(meter.selector_id for meter in METERS if meter.tariffs)
