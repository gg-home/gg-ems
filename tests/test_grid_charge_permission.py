"""Regression tests for tariff-based inverter permission and upgrade defaults."""

import asyncio
import importlib.util
from datetime import datetime
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "ems"
if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [str(ROOT)]
    sys.modules["ems"] = package

from ems.const import GRID_CHARGE_SWITCH, OFFPEAK_WINDOW
from ems.meter_specs import GRID_TARIFF_SELECTOR
from ems.tariffs import (
    Tariff, TariffPlan, choose_model, legacy_plan, migrate_charge_permissions, new_tariff_id,
)


def custom_plan():
    return TariffPlan.from_dict({
        "model": "custom",
        "tariffs": [
            Tariff("cheap", "Daytime special", "sensor.cheap", "10:00-14:00",
                   allow_grid_charge=True).as_dict(),
            Tariff("normal", "Offpeak", "sensor.normal", "14:00-10:00").as_dict(),
            Tariff("retired", "Old cheap", "sensor.retired", "00:00-00:00",
                   active=False, allow_grid_charge=True).as_dict(),
        ],
    })


def v8_data(plan):
    data = plan.as_dict()
    for tariff in data["tariffs"]:
        tariff.pop("allow_grid_charge")
    return data


class TariffPermissionTests(unittest.TestCase):
    def test_existing_dual_defaults_preserve_every_minute_in_both_seasons(self):
        data = v8_data(legacy_plan({"peak_price_entity": "sensor.my_peak"}))
        data["tariffs"][1]["name"] = "Night"
        plan = migrate_charge_permissions(data)
        for month in (1, 7):
            for minute in range(1440):
                now = datetime(2026, month, 15, minute // 60, minute % 60,
                               tzinfo=ZoneInfo("Europe/Sofia"))
                self.assertEqual(plan.allows_grid_charge(plan.at(now).id),
                                 plan.at(now).id == "offpeak")
        self.assertEqual(plan.by_id("peak").price_entity, "sensor.my_peak")
        self.assertEqual(plan.by_id("offpeak").name, "Night")
        self.assertEqual(plan.by_id("offpeak").meter_id, "sensor.ems_grid_energy_daily_offpeak")

    def test_upgrade_custom_and_single_remain_disabled(self):
        custom = v8_data(custom_plan())
        self.assertFalse(any(t.allow_grid_charge for t in migrate_charge_permissions(custom).tariffs))
        single = {"model": "single", "tariffs": [
            Tariff("flat", "Flat", "sensor.flat", "00:00-00:00").as_dict()
        ]}
        self.assertFalse(migrate_charge_permissions(v8_data(TariffPlan.from_dict(single)))
                         .allows_grid_charge("flat"))
        # A custom plan may contain the legacy offpeak ID; it was still disabled in v8.
        dual_as_custom = v8_data(legacy_plan({}))
        dual_as_custom["model"] = "custom"
        self.assertFalse(migrate_charge_permissions(dual_as_custom).allows_grid_charge("offpeak"))

    def test_permission_independent_of_display_name_and_model(self):
        plan = custom_plan()
        self.assertTrue(plan.allows_grid_charge("cheap"))
        for state in ("normal", "retired", "unknown", "unavailable", "missing", None):
            with self.subTest(state=state):
                self.assertFalse(plan.allows_grid_charge(state))
        single = TariffPlan.from_dict({"model": "single", "tariffs": [
            Tariff("flat", "Flat", "sensor.flat", "00:00-00:00",
                   allow_grid_charge=True).as_dict()
        ]})
        self.assertTrue(single.allows_grid_charge("flat"))

    def test_roundtrip_and_preset_switch_keep_explicit_permissions(self):
        original = legacy_plan({}).as_dict()
        original["tariffs"][0]["allow_grid_charge"] = True
        original["tariffs"][1]["allow_grid_charge"] = False
        plan = TariffPlan.from_dict(original)
        self.assertEqual(TariffPlan.from_dict(plan.as_dict()), plan)
        self.assertEqual(migrate_charge_permissions(original), plan)
        draft = choose_model(plan.as_dict(), "single")
        draft["tariffs"][-1]["price_entity"] = "sensor.flat"
        flat = TariffPlan.from_dict(draft)
        self.assertFalse(flat.allows_grid_charge("flat"))
        self.assertFalse(flat.allows_grid_charge("peak"))
        restored = TariffPlan.from_dict(choose_model(flat.as_dict(), "dual"))
        self.assertTrue(restored.allows_grid_charge("peak"))
        self.assertFalse(restored.allows_grid_charge("offpeak"))

    def test_new_defaults_and_reserved_state_ids(self):
        draft = choose_model({"model": "custom", "tariffs": []}, "dual")
        self.assertEqual({t["id"]: t["allow_grid_charge"] for t in draft["tariffs"]},
                         {"peak": False, "offpeak": True})
        self.assertEqual(new_tariff_id("Unavailable", set()), "unavailable_2")
        for value in ("false", 1, None):
            data = custom_plan().as_dict()
            data["tariffs"][0]["allow_grid_charge"] = value
            with self.assertRaisesRegex(ValueError, "invalid_charge_permission"):
                TariffPlan.from_dict(data)
        for reserved in ("unknown", "unavailable"):
            data = {"model": "single", "tariffs": [
                Tariff(reserved, "Flat", "sensor.flat", "00:00-00:00").as_dict()
            ]}
            self.assertFalse(TariffPlan.from_dict(data).allows_grid_charge(reserved))
            data["tariffs"][0]["allow_grid_charge"] = True
            with self.assertRaisesRegex(ValueError, "invalid_charge_permission"):
                TariffPlan.from_dict(data)


def load_controller():
    """Load real EMS controller against isolated Home Assistant test doubles."""
    def module(name, **attrs):
        obj = ModuleType(name)
        obj.__dict__.update(attrs)
        return obj

    modules = [
        module("homeassistant.components.logbook", async_log_entry=Mock()),
        module("homeassistant.const", EVENT_HOMEASSISTANT_STARTED="started"),
        module("homeassistant.core", HomeAssistant=object, callback=lambda fn: fn),
        module("homeassistant.helpers.event", async_track_state_change_event=Mock(side_effect=lambda *a, **k: Mock()),
               async_track_time_change=Mock(side_effect=lambda *a, **k: Mock())),
        module("homeassistant.util", dt=SimpleNamespace(as_local=lambda now: now)),
        module("ems.readings", Readings=Mock()),
    ]
    spec = importlib.util.spec_from_file_location("ems._permission_controller_test", ROOT / "controller.py")
    loaded = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {m.__name__: m for m in modules}):
        spec.loader.exec_module(loaded)
    return loaded


class ControllerPermissionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.module = load_controller()
        self.states = {}
        self.hass = SimpleNamespace(
            states=SimpleNamespace(get=self.states.get),
            services=SimpleNamespace(async_call=AsyncMock()),
            async_create_background_task=lambda work, name: asyncio.create_task(work, name=name),
            is_running=True,
        )
        self.controller = self.module.EmsController(
            self.hass, {GRID_CHARGE_SWITCH: "switch.test_permission"}, custom_plan()
        )

    async def asyncTearDown(self):
        await self.controller.async_stop()

    def set_tariff(self, state):
        old = self.states.get(GRID_TARIFF_SELECTOR)
        new = SimpleNamespace(state=state) if state is not None else None
        if new is None:
            self.states.pop(GRID_TARIFF_SELECTOR, None)
        else:
            self.states[GRID_TARIFF_SELECTOR] = new
        self.controller._grid_tariff_changed(SimpleNamespace(data={"old_state": old, "new_state": new}))

    async def wait_permission(self):
        task = self.controller._tasks.get("grid_permission")
        if task is not None:
            await task
        await asyncio.sleep(0)

    def services(self):
        return [call.args[1] for call in self.hass.services.async_call.await_args_list]

    async def test_startup_missing_tariff_fails_closed_even_without_pv_window(self):
        self.controller.async_start()
        await self.wait_permission()
        self.assertEqual(self.services(), ["turn_off"])
        self.assertFalse(self.controller._started)
        self.hass.services.async_call.assert_awaited_once_with(
            "switch", "turn_off", {}, blocking=True, target={"entity_id": "switch.test_permission"}
        )
        self.set_tariff("cheap")
        await self.wait_permission()
        self.assertEqual(self.services(), ["turn_off", "turn_on"])

    async def test_custom_tariff_transitions_missing_states_and_safeguard(self):
        self.set_tariff("cheap")
        await self.wait_permission()
        self.set_tariff("normal")
        await self.wait_permission()
        self.set_tariff("cheap")
        await self.wait_permission()
        self.set_tariff(None)
        await self.wait_permission()
        self.set_tariff("unavailable")
        await self.wait_permission()
        self.controller._grid_permission_tick(datetime(2026, 12, 14, 0, 5))
        await self.wait_permission()
        self.assertEqual(self.services(), [
            "turn_on", "turn_off", "turn_on", "turn_off", "turn_off", "turn_off"
        ])

    async def test_offpeak_window_event_only_updates_consumption_classification(self):
        self.controller._set_pv_tariff = AsyncMock()
        self.controller._window_changed(SimpleNamespace(data={"entity_id": OFFPEAK_WINDOW}))
        await self.controller._tasks["pv_tariff"]
        self.controller._set_pv_tariff.assert_awaited_once()
        self.hass.services.async_call.assert_not_awaited()

    async def test_later_tariff_transition_not_dropped_during_inflight_command(self):
        entered, release = asyncio.Event(), asyncio.Event()

        async def service(domain, operation, *args, **kwargs):
            if operation == "turn_on":
                entered.set()
                await release.wait()

        self.hass.services.async_call.side_effect = service
        self.set_tariff("cheap")
        await asyncio.wait_for(entered.wait(), 1)
        self.set_tariff("normal")
        release.set()
        await self.wait_permission()
        self.assertEqual(self.services(), ["turn_on", "turn_off"])

    async def test_pending_disable_runs_even_if_previous_enable_fails(self):
        entered, release = asyncio.Event(), asyncio.Event()

        async def service(domain, operation, *args, **kwargs):
            if operation == "turn_on":
                entered.set()
                await release.wait()
                raise RuntimeError("inverter rejected command")

        self.hass.services.async_call.side_effect = service
        self.set_tariff("cheap")
        await asyncio.wait_for(entered.wait(), 1)
        self.set_tariff("normal")
        release.set()
        with self.assertLogs("ems._permission_controller_test", level="ERROR"):
            await self.wait_permission()
        self.assertEqual(self.services(), ["turn_on", "turn_off"])

    async def test_same_tariff_metadata_change_does_not_repeat_command(self):
        self.set_tariff("cheap")
        await self.wait_permission()
        self.set_tariff("cheap")
        await self.wait_permission()
        self.assertEqual(self.services(), ["turn_on"])
