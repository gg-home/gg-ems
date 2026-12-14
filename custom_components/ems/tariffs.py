"""Validated local-time schedules and stable identities for grid tariffs."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import math
import re
from typing import Callable, Mapping

TARIFF_PLAN_KEY = "tariff_plan"
MODELS = ("single", "dual", "custom")
LEGACY_PRICE_ENTITIES = {
    "peak_price_entity": "input_number.energy_price_peak",
    "offpeak_price_entity": "input_number.energy_price_offpeak",
}
CURRENT_TARIFF = "sensor.ems_grid_current_tariff"
CURRENT_PRICE = "sensor.ems_grid_current_price"
NEXT_TARIFF = "sensor.ems_grid_next_tariff"
NEXT_TARIFF_TIME = "sensor.ems_grid_next_tariff_time"

_ID = re.compile(r"[a-z0-9][a-z0-9_]{0,47}")
_PRICE_ENTITY = re.compile(r"(?:sensor|input_number)\.[a-z0-9_]+")
_TIME = re.compile(r"(\d{2}):(\d{2})")
_UNAVAILABLE_TARIFF_STATES = frozenset({"unknown", "unavailable"})


def _minute(value: str) -> int:
    match = _TIME.fullmatch(value.strip())
    if not match:
        raise ValueError("invalid_hours")
    hour, minute = map(int, match.groups())
    if hour > 23 or minute > 59:
        raise ValueError("invalid_hours")
    return hour * 60 + minute


def parse_hours(value: str) -> tuple[tuple[int, int], ...]:
    """Parse comma-separated, half-open wall-clock intervals; equal endpoints mean 24h."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("invalid_hours")
    windows = []
    for period in value.split(","):
        parts = period.split("-")
        if len(parts) != 2:
            raise ValueError("invalid_hours")
        start, end = _minute(parts[0]), _minute(parts[1])
        if start == end and start != 0:
            raise ValueError("invalid_hours")
        windows.append((start, end))
    return tuple(windows)


def _minutes(start: int, end: int):
    if start == end:
        return range(1440)
    if start < end:
        return range(start, end)
    return (*range(start, 1440), *range(end))


@dataclass(frozen=True)
class Tariff:
    """One tariff, with a persistent ID independent of its display name."""

    id: str
    name: str
    price_entity: str
    standard_hours: str
    daylight_hours: str = ""
    active: bool = True
    allow_grid_charge: bool = False

    @property
    def meter_id(self) -> str:
        return f"sensor.ems_grid_energy_daily_{self.id}"

    def windows(self, daylight: bool) -> tuple[tuple[int, int], ...]:
        return parse_hours(self.daylight_hours if daylight and self.daylight_hours.strip()
                           else self.standard_hours)

    def as_dict(self) -> dict:
        return {
            "id": self.id, "name": self.name, "price_entity": self.price_entity,
            "standard_hours": self.standard_hours, "daylight_hours": self.daylight_hours,
            "active": self.active, "allow_grid_charge": self.allow_grid_charge,
        }


@dataclass(frozen=True)
class TariffPlan:
    """An immutable validated plan, including retired meter identities."""

    model: str
    tariffs: tuple[Tariff, ...]
    standard: tuple[Tariff, ...]
    daylight: tuple[Tariff, ...]

    @classmethod
    def from_dict(cls, data: Mapping) -> "TariffPlan":
        model = data.get("model")
        if model not in MODELS:
            raise ValueError("invalid_model")
        tariffs = tuple(Tariff(**item) for item in data.get("tariffs", ()))
        ids = set()
        names = set()
        for tariff in tariffs:
            if not _ID.fullmatch(tariff.id) or tariff.id in ids:
                raise ValueError("duplicate_tariff")
            ids.add(tariff.id)
            if not tariff.name.strip() or len(tariff.name) > 80:
                raise ValueError("invalid_name")
            if not _PRICE_ENTITY.fullmatch(tariff.price_entity):
                raise ValueError("invalid_price")
            if (not isinstance(tariff.allow_grid_charge, bool)
                    or (tariff.allow_grid_charge and tariff.id in _UNAVAILABLE_TARIFF_STATES)):
                raise ValueError("invalid_charge_permission")
            if tariff.active:
                name = tariff.name.strip().casefold()
                if name in names:
                    raise ValueError("duplicate_tariff")
                names.add(name)
        active = tuple(t for t in tariffs if t.active)
        if not active or (model == "single" and len(active) != 1):
            raise ValueError("invalid_model")
        if model == "dual" and {t.id for t in active} != {"peak", "offpeak"}:
            raise ValueError("invalid_model")

        def schedule(daylight: bool) -> tuple[Tariff, ...]:
            minutes = [None] * 1440
            for tariff in active:
                for start, end in tariff.windows(daylight):
                    for minute in _minutes(start, end):
                        if minutes[minute] is not None:
                            raise ValueError("overlapping_hours")
                        minutes[minute] = tariff
            if any(tariff is None for tariff in minutes):
                raise ValueError("uncovered_hours")
            return tuple(minutes)

        return cls(model, tariffs, schedule(False), schedule(True))

    @property
    def active(self) -> tuple[Tariff, ...]:
        return tuple(tariff for tariff in self.tariffs if tariff.active)

    def at(self, now: datetime) -> Tariff:
        """Resolve a local wall-clock minute, including daylight-saving changes."""
        schedule = self.daylight if (now.dst() or timedelta()) > timedelta() else self.standard
        return schedule[now.hour * 60 + now.minute]

    def by_id(self, tariff_id: str) -> Tariff:
        for tariff in self.tariffs:
            if tariff.id == tariff_id:
                return tariff
        raise ValueError("unknown_tariff")

    def allows_grid_charge(self, tariff_id: str | None) -> bool:
        """Only an active tariff with explicit permission may enable grid charging."""
        if tariff_id is None or tariff_id in _UNAVAILABLE_TARIFF_STATES:
            return False
        return any(t.id == tariff_id and t.active and t.allow_grid_charge
                   for t in self.tariffs)

    def next_change(self, now: datetime) -> tuple[Tariff, datetime] | None:
        """Find the next real instant of a tariff change, skipping nonexistent local times."""
        if len(self.active) == 1:
            return None
        current = self.at(now).id
        instant = now.astimezone(timezone.utc).replace(second=0, microsecond=0)
        # A complete daily schedule must change within two real days, even on DST days.
        for minute in range(1, 2881):
            candidate = (instant + timedelta(minutes=minute)).astimezone(now.tzinfo)
            tariff = self.at(candidate)
            if tariff.id != current:
                return tariff, candidate
        return None

    def as_dict(self) -> dict:
        return {"model": self.model, "tariffs": [tariff.as_dict() for tariff in self.tariffs]}


def legacy_plan(saved: Mapping) -> TariffPlan:
    """Preserve each installation's two configured price sources and exact old schedule."""
    peak = saved.get("peak_price_entity", LEGACY_PRICE_ENTITIES["peak_price_entity"])
    offpeak = saved.get("offpeak_price_entity", LEGACY_PRICE_ENTITIES["offpeak_price_entity"])
    return TariffPlan.from_dict({
        "model": "dual",
        "tariffs": [
            Tariff("peak", "Peak", peak, "06:00-22:00", "07:00-23:00").as_dict(),
            Tariff("offpeak", "Offpeak", offpeak, "22:00-06:00", "23:00-07:00",
                   allow_grid_charge=True).as_dict(),
        ],
    })


def migrate_charge_permissions(data: Mapping) -> TariffPlan:
    """Preserve v8 permission behavior; single/custom plans were disabled."""
    model = data.get("model")
    tariffs = []
    for item in data.get("tariffs", ()):
        tariff = dict(item)
        tariff.setdefault("allow_grid_charge",
                          model == "dual" and tariff["id"] == "offpeak" and tariff.get("active", True))
        tariffs.append(tariff)
    return TariffPlan.from_dict({"model": model, "tariffs": tariffs})


def new_tariff_id(name: str, existing: set[str]) -> str:
    """Allocate a permanent non-reused ID, reserving preset identities."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "tariff"
    reserved = existing | {"peak", "offpeak", "flat"} | _UNAVAILABLE_TARIFF_STATES
    candidate = slug
    suffix = 2
    while candidate in reserved:
        candidate = f"{slug}_{suffix}"
        suffix += 1
    return candidate


def choose_model(draft: Mapping, model: str) -> dict:
    """Switch presets without deleting any previous meter identities."""
    tariffs = [dict(tariff) for tariff in draft.get("tariffs", ())]
    if model == "custom":
        return {"model": model, "tariffs": tariffs}
    ids = ("flat",) if model == "single" else ("peak", "offpeak")
    defaults = {
        "flat": ("Flat", "00:00-00:00", ""),
        "peak": ("Peak", "06:00-22:00", "07:00-23:00"),
        "offpeak": ("Offpeak", "22:00-06:00", "23:00-07:00"),
    }
    for tariff in tariffs:
        tariff["active"] = tariff["id"] in ids
    for tariff_id in ids:
        if any(tariff["id"] == tariff_id for tariff in tariffs):
            continue
        name, standard, daylight = defaults[tariff_id]
        tariffs.append(Tariff(tariff_id, name, "", standard, daylight,
                              allow_grid_charge=(tariff_id == "offpeak")).as_dict())
    # An unconfigured preset discarded before saving has no historical meter.
    return {"model": model, "tariffs": [t for t in tariffs if t["active"] or t["price_entity"]]}


def daily_cost(plan: TariffPlan, energy: Callable[[str], float],
               price: Callable[[str], float]) -> float:
    """Include today's retired meter balances, without charging inactive zero meters."""
    total = 0.0
    for tariff in plan.tariffs:
        amount = energy(tariff.meter_id)
        if not tariff.active and amount == 0:
            continue
        rate = price(tariff.price_entity)
        if not math.isfinite(amount) or not math.isfinite(rate):
            raise ValueError("Non-finite grid energy or price")
        total += amount * rate
    return round(total, 2)
