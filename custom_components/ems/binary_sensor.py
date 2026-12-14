"""Native tariff and PV window entities."""

from collections.abc import Callable
from datetime import datetime

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import (
    async_call_later, async_track_state_change_event, async_track_time_change,
)
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import (
    GRID_CHARGE_ALLOWED, OFFPEAK_WINDOW, PV_OFF_WATTS, PV_ON_WATTS, PV_POWER,
    PV_POWER_DELAY, PV_WINDOW, SUN, SUN_DELAY,
)
from .calculations import is_offpeak, pv_window_state, sun_in_window
from .entity_config import entity_id_map, entry_tariff_plan, resolve_entity_id
from .tariffs import TariffPlan
from .meter_specs import GRID_TARIFF_SELECTOR
from .devices import device_info
from .device_specs import GRID, SOLAR
from .readings import Readings


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create the EMS windows and tariff-based charging permission."""
    plan = entry_tariff_plan(entry)
    async_add_entities([GridOffpeakWindow(plan), GridChargeAllowed(plan),
                        PvHoursWindow(entity_id_map(entry))])


class GridChargeAllowed(BinarySensorEntity):
    """Report configured tariff permission, not actual inverter charging."""

    _attr_name = "EMS Grid Charge Allowed"
    _attr_unique_id = "ems_grid_charge_allowed"
    _attr_should_poll = False
    _attr_device_info = device_info(GRID)
    entity_id = GRID_CHARGE_ALLOWED

    def __init__(self, plan: TariffPlan) -> None:
        self._plan = plan

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(self.hass, [GRID_TARIFF_SELECTOR], self._changed)
        )
        self._refresh()

    @callback
    def _refresh(self) -> None:
        state = self.hass.states.get(GRID_TARIFF_SELECTOR)
        self._attr_is_on = self._plan.allows_grid_charge(state.state if state else None)

    @callback
    def _changed(self, _event) -> None:
        previous = self.is_on
        self._refresh()
        if previous != self.is_on:
            self.async_write_ha_state()


class GridOffpeakWindow(BinarySensorEntity):
    """Calculate the active tariff using local time."""

    _attr_name = "EMS Grid Offpeak Window"
    _attr_unique_id = "ems_grid_offpeak_window"
    _attr_should_poll = False
    entity_id = OFFPEAK_WINDOW
    _attr_device_info = device_info(GRID)

    def __init__(self, plan: TariffPlan) -> None:
        self._plan = plan

    def _offpeak(self, now: datetime) -> bool:
        # Non-dual PV classification remains legacy until stage 3.
        return self._plan.at(now).id == "offpeak" if self._plan.model == "dual" else is_offpeak(now)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._attr_is_on = self._offpeak(dt_util.now())
        self.async_on_remove(
            async_track_time_change(self.hass, self._tick, minute=range(60), second=0)
        )

    @property
    def icon(self) -> str:
        return "mdi:clock-night" if self.is_on else "mdi:clock-outline"

    @callback
    def _tick(self, now: datetime) -> None:
        new_state = self._offpeak(dt_util.as_local(now))
        if new_state != self.is_on:
            self._attr_is_on = new_state
            self.async_write_ha_state()


class PvHoursWindow(BinarySensorEntity, RestoreEntity):
    """Preserve independent trigger durations and asymmetric hysteresis."""

    _attr_name = "EMS PV Hours Window"
    _attr_unique_id = "ems_pv_hours_window"
    _attr_should_poll = False
    entity_id = PV_WINDOW
    _attr_device_info = device_info(SOLAR)

    def __init__(self, entity_ids: dict[str, str] | None = None) -> None:
        self._entity_ids = entity_ids or {}
        self._conditions: dict[str, bool] = {}
        self._timers: dict[str, Callable[[], None]] = {}

    def _inputs(self) -> tuple[float, float, float]:
        readings = Readings(self.hass, self._entity_ids)
        return (
            readings.number(PV_POWER),
            readings.attribute(SUN, "elevation"),
            readings.attribute(SUN, "azimuth"),
        )

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        previous = await self.async_get_last_state()
        power, elevation, azimuth = self._inputs()
        valid_sun = sun_in_window(elevation, azimuth)
        self._attr_is_on = (
            previous.state == "on" if previous and previous.state in ("on", "off")
            else pv_window_state(False, power, valid_sun)
        )
        self._set_attributes()
        self.async_on_remove(self._cancel_timers)
        self.async_on_remove(
            async_track_state_change_event(
                self.hass,
                (resolve_entity_id(PV_POWER, self._entity_ids), SUN),
                self._source_changed,
            )
        )
        self._update_triggers()

    @callback
    def _cancel_timers(self) -> None:
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()

    @callback
    def _source_changed(self, _event) -> None:
        self._update_triggers()

    @callback
    def _update_triggers(self) -> None:
        power, elevation, azimuth = self._inputs()
        valid_sun = sun_in_window(elevation, azimuth)
        pv_state = self.hass.states.get(resolve_entity_id(PV_POWER, self._entity_ids))
        try:
            float(pv_state.state if pv_state else None)
            numeric_power = True
        except (TypeError, ValueError):
            numeric_power = False
        conditions = {
            "pv_high": (numeric_power and power > PV_ON_WATTS, PV_POWER_DELAY),
            "pv_low": (numeric_power and power < PV_OFF_WATTS, PV_POWER_DELAY),
            "sun_enter": (valid_sun, SUN_DELAY),
            "sun_leave": (not valid_sun, SUN_DELAY),
        }
        for key, (active, delay) in conditions.items():
            if active == self._conditions.get(key, False):
                continue
            self._conditions[key] = active
            if cancel := self._timers.pop(key, None):
                cancel()
            if active:
                self._timers[key] = async_call_later(
                    self.hass, delay, self._timer_callback(key)
                )

    def _timer_callback(self, key: str) -> Callable[[datetime], None]:
        @callback
        def mature(_now: datetime) -> None:
            self._timers.pop(key, None)
            if not self._conditions.get(key):
                return
            power, elevation, azimuth = self._inputs()
            self._attr_is_on = pv_window_state(
                bool(self.is_on), power, sun_in_window(elevation, azimuth)
            )
            self._set_attributes()
            self.async_write_ha_state()

        return mature

    @callback
    def _set_attributes(self) -> None:
        sun = self.hass.states.get(SUN)
        pv = self.hass.states.get(resolve_entity_id(PV_POWER, self._entity_ids))
        self._attr_extra_state_attributes = {
            "elevation": sun.attributes.get("elevation") if sun else None,
            "azimuth": sun.attributes.get("azimuth") if sun else None,
            "pv_power": pv.state if pv else "unknown",
        }
