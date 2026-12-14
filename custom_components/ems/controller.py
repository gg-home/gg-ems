"""EMS event-driven tariff and battery charging controller."""

import asyncio
from collections.abc import Callable, Coroutine
from datetime import datetime
import logging
from typing import Any

from homeassistant.components.logbook import async_log_entry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.util import dt as dt_util

from .activity import EmsActivity
from .calculations import is_smart_charge_window, pv_tariff
from .const import (
    ACTIVITY_ENTITY_ID, BATTERY_SOC, CHARGE_CAPACITY, CHARGE_MODE,
    GRID_CHARGE_SWITCH, NIGHT_TARGET, OFFPEAK_WINDOW, PV_TARIFF_LABEL, PV_WINDOW, SUN,
)
from .meter_specs import GRID_TARIFF_SELECTOR, METER_SELECTORS
from .readings import Readings
from .tariffs import TariffPlan, legacy_plan

_LOGGER = logging.getLogger(__name__)


class EmsController:
    """Own automation subscriptions, tasks and inverter service calls."""

    def __init__(
        self, hass: HomeAssistant, entity_ids: dict[str, str] | None = None,
        plan: TariffPlan | None = None,
    ) -> None:
        self.hass = hass
        self._entity_ids = entity_ids or {}
        self._plan = plan or legacy_plan({})
        self._readings = Readings(hass, self._entity_ids)
        self._activity = EmsActivity(
            lambda message: async_log_entry(
                hass, "EMS Activity", message, entity_id=ACTIVITY_ENTITY_ID
            )
        )
        self._unsubscribers: list[Callable[[], None]] = []
        self._start_unsubscribe: Callable[[], None] | None = None
        self._ready_unsubscribe: Callable[[], None] | None = None
        self._tasks: dict[str, asyncio.Task] = {}
        self._pending_tasks: set[asyncio.Task] = set()
        self._started = False
        self._permission_started = False
        self._permission_pending = False

    @callback
    def async_start(self) -> None:
        """Start after Home Assistant has finished loading entities."""
        _LOGGER.debug("Starting EMS controller (HA running=%s)", self.hass.is_running)
        if self.hass.is_running:
            self._start_grid_permission()
            self._activate_when_ready()
        else:
            self._start_unsubscribe = self.hass.bus.async_listen_once(
                EVENT_HOMEASSISTANT_STARTED, self._on_start
            )

    @callback
    def _on_start(self, _event) -> None:
        self._start_unsubscribe = None
        self._start_grid_permission()
        self._activate_when_ready()

    @callback
    def _start_grid_permission(self) -> None:
        """Start permission independently of PV readiness; missing tariff fails closed."""
        if self._permission_started:
            return
        self._permission_started = True
        self._unsubscribers.extend((
            async_track_state_change_event(
                self.hass, [GRID_TARIFF_SELECTOR], self._grid_tariff_changed
            ),
            async_track_time_change(
                self.hass, self._grid_permission_tick, hour=0, minute=5, second=0
            ),
        ))
        self._request_grid_permission()

    @callback
    def _activate_when_ready(self, _event=None) -> None:
        if any(self.hass.states.get(e) is None for e in (OFFPEAK_WINDOW, PV_WINDOW, GRID_TARIFF_SELECTOR)):
            _LOGGER.debug("Waiting for EMS PV and offpeak window entities")
            if self._ready_unsubscribe is None:
                self._ready_unsubscribe = async_track_state_change_event(
                    self.hass, (OFFPEAK_WINDOW, PV_WINDOW, GRID_TARIFF_SELECTOR), self._activate_when_ready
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
        _LOGGER.debug("EMS controller activated; registering automation listeners")
        self._activity.publish("EMS controller activated")
        self._unsubscribers.extend((
            async_track_state_change_event(
                self.hass, (OFFPEAK_WINDOW, PV_WINDOW), self._window_changed
            ),
            async_track_time_change(self.hass, self._charge_tick, minute=[0, 30], second=0),
        ))
        self._publish_grid_tariff()
        self._run("pv_tariff", self._set_pv_tariff())

    async def async_stop(self) -> None:
        """Remove listeners and cancel in-flight automation tasks."""
        _LOGGER.debug("Stopping EMS controller; cancelling pending automation tasks")
        self._started = False
        self._permission_started = False
        self._permission_pending = False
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
    def _run(self, key: str, work: Coroutine[Any, Any, None]) -> None:
        """Run at most one task for each control operation."""
        previous = self._tasks.get(key)
        if previous and not previous.done():
            _LOGGER.debug("Skipping %s: previous execution still running", key)
            work.close()
            return
        _LOGGER.debug("Starting EMS automation %s", key)
        task = self.hass.async_create_background_task(work, f"ems_{key}")
        self._tasks[key] = task
        self._pending_tasks.add(task)

        @callback
        def finished(completed: asyncio.Task) -> None:
            self._pending_tasks.discard(completed)
            if self._tasks.get(key) is completed:
                self._tasks.pop(key, None)
            if completed.cancelled():
                _LOGGER.debug("EMS automation %s cancelled", key)
            elif (error := completed.exception()) is not None:
                _LOGGER.error(
                    "EMS automation %s failed: %s", key, error,
                    exc_info=(type(error), error, error.__traceback__),
                )
                self._activity.publish(f"{key.replace('_', ' ').capitalize()} failed: {error}")
            else:
                _LOGGER.debug("EMS automation %s completed", key)

        task.add_done_callback(finished)

    @callback
    def _window_changed(self, event) -> None:
        entity_id = event.data["entity_id"]
        new, old = event.data.get("new_state"), event.data.get("old_state")
        _LOGGER.debug(
            "Window event %s: %s -> %s", entity_id,
            old.state if old else None, new.state if new else None,
        )
        self._run("pv_tariff", self._set_pv_tariff())

    @callback
    def _grid_permission_tick(self, now: datetime) -> None:
        """Reapply grid charging permission daily at 00:05 local time."""
        _LOGGER.debug("Grid charge permission safeguard triggered at %s", now)
        self._request_grid_permission()

    @callback
    def _request_grid_permission(self) -> None:
        """Coalesce requests without dropping a transition during a service call."""
        self._permission_pending = True
        self._run("grid_permission", self._drain_grid_permission())

    async def _drain_grid_permission(self) -> None:
        while self._permission_pending:
            self._permission_pending = False
            try:
                await self._set_grid_permission()
            except Exception:
                if not self._permission_pending:
                    raise
                _LOGGER.exception("Grid permission command failed; applying pending tariff decision")

    @callback
    def _charge_tick(self, now: datetime) -> None:
        _LOGGER.debug("Smart charge schedule triggered at %s", now)
        self._run("smart_charge", self._smart_charge(dt_util.as_local(now)))

    async def _call(self, domain: str, service: str, target: dict, data: dict | None = None) -> None:
        _LOGGER.debug("Calling %s.%s target=%s data=%s", domain, service, target, data or {})
        await self.hass.services.async_call(
            domain, service, data or {}, blocking=True, target=target
        )
        _LOGGER.debug("Service %s.%s completed for target=%s", domain, service, target)

    @callback
    def _grid_tariff_changed(self, event) -> None:
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if (old.state if old else None) != (new.state if new else None):
            self._publish_grid_tariff()
            self._request_grid_permission()

    @callback
    def _publish_grid_tariff(self) -> None:
        state = self.hass.states.get(GRID_TARIFF_SELECTOR)
        if state is not None and state.state in {t.id for t in self._plan.active}:
            self._activity.publish(
                f"Grid tariff active: {state.state}", key="grid_tariff", value=state.state
            )

    async def _set_pv_tariff(self) -> None:
        pv = self._readings.is_state(PV_WINDOW, "on")
        offpeak = self._readings.is_state(OFFPEAK_WINDOW, "on")
        azimuth = self._readings.attribute(SUN, "azimuth")
        option = pv_tariff(pv, offpeak, azimuth)
        _LOGGER.debug(
            "PV tariff decision: pv=%s offpeak=%s azimuth=%s requested=%s",
            pv, offpeak, azimuth, option,
        )
        await self._call(
            "select", "select_option",
            {"label_id": PV_TARIFF_LABEL, "entity_id": list(METER_SELECTORS)},
            {"option": option},
        )
        self._activity.publish(f"PV tariff change requested: {option}", key="pv_tariff", value=option)

    async def _set_grid_permission(self) -> None:
        # The configured tariff is authoritative, regardless of its name or model.
        # Unknown, unavailable, missing and retired tariffs all fail closed.
        state = self.hass.states.get(GRID_TARIFF_SELECTOR)
        tariff_id = state.state if state else None
        service = "turn_on" if self._plan.allows_grid_charge(tariff_id) else "turn_off"
        grid_charge_entity = self._entity_ids.get(
            GRID_CHARGE_SWITCH, GRID_CHARGE_SWITCH
        )
        previous = self.hass.states.get(grid_charge_entity)
        _LOGGER.debug("Grid charge permission: tariff=%s current=%s requested=%s",
                      tariff_id, previous, service)
        await self._call("switch", service, {"entity_id": grid_charge_entity})
        permission = "enable" if service == "turn_on" else "disable"
        self._activity.publish(
            f"Grid charging permission: {permission} requested (tariff {tariff_id or 'unavailable'})",
            key="grid_permission", value=service,
        )

    async def _smart_charge(self, now: datetime) -> None:
        if self._plan.model != "dual":
            return  # Stage 3 will define charging policy for non-dual models.
        current = self._readings.number(BATTERY_SOC)
        target = round(self._readings.number(NIGHT_TARGET))
        active = is_smart_charge_window(now)
        _LOGGER.debug(
            "Smart charge decision: time=%s active=%s SOC=%s target=%s "
            "SOC source=%s target source=%s grid permission=%s",
            now, active, current, target, self.hass.states.get(self._entity_ids.get(BATTERY_SOC, BATTERY_SOC)),
            self.hass.states.get(NIGHT_TARGET),
            self.hass.states.get(self._entity_ids.get(GRID_CHARGE_SWITCH, GRID_CHARGE_SWITCH)),
        )
        if active:
            await self._call(
                "select",
                "select_option",
                {"entity_id": self._entity_ids.get(CHARGE_MODE, CHARGE_MODE)},
                {"option": "Allow Grid"},
            )
            self._activity.publish(
                f"Battery grid charging requested (SOC {current:g}%)",
                key="charge_mode", value="Allow Grid",
            )
            await self._call(
                "number",
                "set_value",
                {"entity_id": self._entity_ids.get(CHARGE_CAPACITY, CHARGE_CAPACITY)},
                {"value": target},
            )
            self._activity.publish(
                f"Battery charging target requested: {target}% (SOC {current:g}%)",
                key="charge_target", value=target,
            )
            _LOGGER.info("Grid charging ENABLED (SoC %s%%, target %s%%). Time: %s",
                         current, target, now.strftime("%H:%M"))
        else:
            await self._call(
                "select",
                "select_option",
                {"entity_id": self._entity_ids.get(CHARGE_MODE, CHARGE_MODE)},
                {"option": "No Grid or Gen"},
            )
            self._activity.publish(
                "Battery grid charging stop requested",
                key="charge_mode", value="No Grid or Gen",
            )
            _LOGGER.info("Grid charging DISABLED. Time: %s", now.strftime("%H:%M"))
