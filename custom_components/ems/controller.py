"""Translate the five EMS control automations to Home Assistant events."""

import asyncio
from collections.abc import Callable, Coroutine
from datetime import datetime
import logging
from typing import Any

from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.util import dt as dt_util

from .calculations import is_smart_charge_window, pv_tariff
from .const import (
    BATTERY_SOC, CHARGE_CAPACITY, CHARGE_MODE, EVN_SELECTOR, GRID_CHARGE_SWITCH,
    NIGHT_TARGET, OFFPEAK_WINDOW, PV_TARIFF_LABEL, PV_WINDOW, SOLCAST_LAST_POLL,
    SOLCAST_MAX_CALLS, SOLCAST_OFFPEAK_INTERVAL, SOLCAST_OFFPEAK_MIN_AGE,
    SOLCAST_PV_INTERVAL, SOLCAST_PV_MIN_AGE, SUN,
)
from .readings import Readings

_LOGGER = logging.getLogger(__name__)


class EmsController:
    """Own automation subscriptions, tasks and inverter service calls."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._readings = Readings(hass)
        self._unsubscribers: list[Callable[[], None]] = []
        self._start_unsubscribe: Callable[[], None] | None = None
        self._ready_unsubscribe: Callable[[], None] | None = None
        self._tasks: dict[str, asyncio.Task] = {}
        self._pending_tasks: set[asyncio.Task] = set()
        self._started = False

    @callback
    def async_start(self) -> None:
        """Start after Home Assistant has finished loading entities."""
        if self.hass.is_running:
            self._activate_when_ready()
        else:
            self._start_unsubscribe = self.hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STARTED, self._on_start
            )

    @callback
    def _on_start(self, _event) -> None:
        self._start_unsubscribe = None
        self._activate_when_ready()

    @callback
    def _activate_when_ready(self, _event=None) -> None:
        if any(self.hass.states.get(e) is None for e in (OFFPEAK_WINDOW, PV_WINDOW)):
            if self._ready_unsubscribe is None:
                self._ready_unsubscribe = async_track_state_change_event(
                    self.hass, (OFFPEAK_WINDOW, PV_WINDOW), self._activate_when_ready
                )
            return
        if self._ready_unsubscribe is not None:
            self._ready_unsubscribe()
            self._ready_unsubscribe = None
        self._activate()

    @callback
    def _activate(self) -> None:
        if self._started:
            return
        self._started = True
        self._unsubscribers.extend((
            async_track_state_change_event(
                self.hass, (OFFPEAK_WINDOW, PV_WINDOW), self._window_changed
            ),
            async_track_time_change(self.hass, self._charge_tick, minute=[0, 30], second=0),
        ))
        self._run("evn_tariff", self._set_evn_tariff())
        self._run("pv_tariff", self._set_pv_tariff())
        self._run("grid_permission", self._set_grid_permission())
        self._run("solcast", self._update_solcast(), restart=True)

    async def async_stop(self) -> None:
        """Remove listeners and cancel in-flight automation tasks."""
        self._started = False
        if self._start_unsubscribe is not None:
            self._start_unsubscribe()
            self._start_unsubscribe = None
        if self._ready_unsubscribe is not None:
            self._ready_unsubscribe()
            self._ready_unsubscribe = None
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()
        tasks = list(self._pending_tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()
        self._pending_tasks.clear()

    @callback
    def _run(self, key: str, work: Coroutine[Any, Any, None], *, restart: bool = False) -> None:
        """Implement the original single/restart automation modes."""
        previous = self._tasks.get(key)
        if previous and not previous.done():
            if not restart:
                work.close()
                return
            previous.cancel()
        # Forecast loops sleep for hours; they must not block HA startup.
        task = self.hass.async_create_background_task(work, f"ems_{key}")
        self._tasks[key] = task
        self._pending_tasks.add(task)

        @callback
        def finished(completed: asyncio.Task) -> None:
            self._pending_tasks.discard(completed)
            if self._tasks.get(key) is completed:
                self._tasks.pop(key, None)
            if not completed.cancelled() and (error := completed.exception()):
                _LOGGER.error("EMS automation %s failed: %s", key, error)

        task.add_done_callback(finished)

    @callback
    def _window_changed(self, event) -> None:
        entity_id = event.data["entity_id"]
        if entity_id == OFFPEAK_WINDOW:
            self._run("evn_tariff", self._set_evn_tariff())
            self._run("grid_permission", self._set_grid_permission())
        self._run("pv_tariff", self._set_pv_tariff())
        new, old = event.data.get("new_state"), event.data.get("old_state")
        if new and new.state == "on" and (old is None or old.state != "on"):
            self._run("solcast", self._update_solcast(), restart=True)

    @callback
    def _charge_tick(self, now: datetime) -> None:
        self._run("smart_charge", self._smart_charge(dt_util.as_local(now)))

    async def _call(self, domain: str, service: str, target: dict, data: dict | None = None) -> None:
        await self.hass.services.async_call(
            domain, service, data or {}, blocking=True, target=target
        )

    async def _set_evn_tariff(self) -> None:
        option = "offpeak" if self._readings.is_state(OFFPEAK_WINDOW, "on") else "peak"
        await self._call("select", "select_option", {"entity_id": EVN_SELECTOR}, {"option": option})

    async def _set_pv_tariff(self) -> None:
        option = pv_tariff(
            self._readings.is_state(PV_WINDOW, "on"),
            self._readings.is_state(OFFPEAK_WINDOW, "on"),
            self._readings.attribute(SUN, "azimuth"),
        )
        await self._call("select", "select_option", {"label_id": PV_TARIFF_LABEL}, {"option": option})

    async def _set_grid_permission(self) -> None:
        # Unknown, unavailable and missing all fail closed, as requested.
        service = "turn_on" if self._readings.is_state(OFFPEAK_WINDOW, "on") else "turn_off"
        await self._call("switch", service, {"entity_id": GRID_CHARGE_SWITCH})

    async def _smart_charge(self, now: datetime) -> None:
        current = self._readings.number(BATTERY_SOC)
        target = round(self._readings.number(NIGHT_TARGET))
        if is_smart_charge_window(now):
            await self._call("select", "select_option", {"entity_id": CHARGE_MODE},
                             {"option": "Allow Grid"})
            await self._call("number", "set_value", {"entity_id": CHARGE_CAPACITY},
                             {"value": target})
            _LOGGER.info("Grid charging ENABLED (SoC %s%%, target %s%%). Time: %s",
                         current, target, now.strftime("%H:%M"))
        else:
            await self._call("select", "select_option", {"entity_id": CHARGE_MODE},
                             {"option": "No Grid or Gen"})
            _LOGGER.info("Grid charging DISABLED. Time: %s", now.strftime("%H:%M"))

    async def _update_solcast(self) -> None:
        last = self.hass.states.get(SOLCAST_LAST_POLL)
        if last is None:
            return
        try:
            timestamp = dt_util.parse_datetime(last.state)
            if timestamp is None:
                return
            age = (dt_util.utcnow() - dt_util.as_utc(timestamp)).total_seconds()
        except (ValueError, TypeError):
            return
        if self._readings.is_state(OFFPEAK_WINDOW, "on") and age > SOLCAST_OFFPEAK_MIN_AGE:
            window, delay = OFFPEAK_WINDOW, SOLCAST_OFFPEAK_INTERVAL
        elif self._readings.is_state(PV_WINDOW, "on") and age > SOLCAST_PV_MIN_AGE:
            window, delay = PV_WINDOW, SOLCAST_PV_INTERVAL
        else:
            return
        for _ in range(SOLCAST_MAX_CALLS):
            await self.hass.services.async_call("solcast_solar", "update_forecasts", blocking=True)
            await asyncio.sleep(delay)
            if self._readings.is_state(window, "off"):
                return
