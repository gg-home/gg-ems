"""Regression tests for tariff scheduling, migration and stable meter identities."""

from datetime import datetime
from pathlib import Path
from types import ModuleType
import sys
import unittest
from zoneinfo import ZoneInfo

if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")
    ]
    sys.modules["ems"] = package

from ems.calculations import is_offpeak, daily_grid_energy_cost
from ems.meter_specs import configured_meter_entities, GRID_METER_ENTITIES, METER_SELECTORS
from ems.tariffs import (
    Tariff, TariffPlan, choose_model, daily_cost, legacy_plan, new_tariff_id, parse_hours,
)

SOFIA = ZoneInfo("Europe/Sofia")


def tariff(tariff_id, hours, daylight="", active=True):
    return Tariff(tariff_id, tariff_id.title(), f"sensor.price_{tariff_id}",
                  hours, daylight, active).as_dict()


def custom(*tariffs):
    return TariffPlan.from_dict({"model": "custom", "tariffs": list(tariffs)})


class TariffTests(unittest.TestCase):
    def test_existing_tariff_sources_and_ids_are_preserved(self):
        plan = legacy_plan({"peak_price_entity": "sensor.my_peak",
                            "offpeak_price_entity": "input_number.other_offpeak"})
        self.assertEqual(plan.by_id("peak").price_entity, "sensor.my_peak")
        self.assertEqual(plan.by_id("offpeak").price_entity, "input_number.other_offpeak")
        meter_ids = {spec.entity_id for spec in configured_meter_entities(plan)}
        self.assertTrue(all(spec.entity_id in meter_ids for spec in GRID_METER_ENTITIES))
        self.assertTrue(all(selector in meter_ids for selector in METER_SELECTORS))
        self.assertEqual(TariffPlan.from_dict(plan.as_dict()), plan)

    def test_migrated_dual_matches_original_clock_every_minute(self):
        plan = legacy_plan({})
        for month in (1, 7):
            for minute in range(1440):
                now = datetime(2026, month, 15, minute // 60, minute % 60, tzinfo=SOFIA)
                self.assertEqual(plan.at(now).id == "offpeak", is_offpeak(now))

    def test_single_tariff_has_no_next_transition(self):
        plan = TariffPlan.from_dict({"model": "single", "tariffs": [tariff("flat", "00:00-00:00")]})
        now = datetime(2026, 12, 14, 8, tzinfo=SOFIA)
        self.assertEqual(plan.at(now).id, "flat")
        self.assertIsNone(plan.next_change(now))

    def test_custom_split_and_cross_midnight_boundaries(self):
        plan = custom(
            tariff("cheap", "22:00-06:00, 13:00-15:00"),
            tariff("normal", "06:00-13:00, 15:00-18:00"),
            tariff("expensive", "18:00-22:00"),
        )
        for h, m, expected in [(0, 0, "cheap"), (5, 59, "cheap"), (6, 0, "normal"),
                               (13, 0, "cheap"), (15, 0, "normal"),
                               (18, 0, "expensive"), (22, 0, "cheap")]:
            self.assertEqual(plan.at(datetime(2026, 1, 1, h, m, tzinfo=SOFIA)).id, expected)
        next_tariff, when = plan.next_change(datetime(2026, 1, 1, 21, 59, 59, tzinfo=SOFIA))
        self.assertEqual((next_tariff.id, when.hour, when.minute), ("cheap", 22, 0))

    def test_invalid_ranges_and_coverage(self):
        for hours in ("", "24:00-06:00", "06:60-07:00", "06:00-06:00", "6:00-07:00"):
            with self.subTest(hours=hours), self.assertRaisesRegex(ValueError, "invalid_hours"):
                parse_hours(hours)
        with self.assertRaisesRegex(ValueError, "uncovered_hours"):
            custom(tariff("a", "00:00-12:00"))
        with self.assertRaisesRegex(ValueError, "overlapping_hours"):
            custom(tariff("a", "00:00-13:00"), tariff("b", "12:00-00:00"))
        with self.assertRaisesRegex(ValueError, "uncovered_hours"):
            custom(tariff("a", "00:00-12:00", "00:00-11:00"),
                   tariff("b", "12:00-00:00"))
        with self.assertRaisesRegex(ValueError, "overlapping_hours"):
            custom(tariff("a", "00:00-00:00, 01:00-02:00"))

    def test_dst_nonexistent_hour(self):
        plan = custom(tariff("a", "03:30-05:00"), tariff("b", "05:00-03:30"))
        now = datetime(2026, 3, 29, 2, 59, tzinfo=SOFIA)
        next_tariff, when = plan.next_change(now)
        self.assertEqual(next_tariff.id, "a")
        self.assertEqual((when.hour, when.minute), (4, 0))

    def test_dst_repeated_hour(self):
        plan = custom(tariff("a", "03:15-03:45"), tariff("b", "03:45-03:15"))
        now = datetime(2026, 10, 25, 3, 50, tzinfo=SOFIA, fold=0)
        next_tariff, when = plan.next_change(now)
        self.assertEqual(next_tariff.id, "a")
        self.assertEqual((when.hour, when.minute, when.fold), (3, 15, 1))
        self.assertGreater(when.timestamp(), now.timestamp())

    def test_retired_meter_identity_and_daily_cost(self):
        saved = legacy_plan({}).as_dict()
        draft = choose_model(saved, "single")
        for t in draft["tariffs"]:
            if t["id"] == "flat":
                t["price_entity"] = "sensor.flat_price"
        plan = TariffPlan.from_dict(draft)
        self.assertEqual([t.id for t in plan.active], ["flat"])
        self.assertEqual({t.id for t in plan.tariffs}, {"peak", "offpeak", "flat"})
        energy = {t.meter_id: value for t, value in zip(plan.tariffs, (4, 2, 3))}
        prices = {t.price_entity: value for t, value in zip(plan.tariffs, (0.25, 0.10, 0.2))}
        self.assertEqual(daily_cost(plan, energy.__getitem__, prices.__getitem__), 1.8)
        self.assertEqual(len([s for s in configured_meter_entities(plan)
                              if s.meter.key == "grid_energy_daily"]), 4)
        restored = TariffPlan.from_dict(choose_model(plan.as_dict(), "dual"))
        self.assertEqual([t.id for t in restored.active], ["peak", "offpeak"])
        self.assertEqual(restored.by_id("peak").meter_id, plan.by_id("peak").meter_id)

    def test_daily_cost_preserves_dual_formula(self):
        plan = legacy_plan({})
        amounts = {plan.by_id("peak").meter_id: 0.4, plan.by_id("offpeak").meter_id: 33.7}
        prices = {plan.by_id("peak").price_entity: 0.25,
                  plan.by_id("offpeak").price_entity: 0.15}
        self.assertEqual(daily_cost(plan, amounts.__getitem__, prices.__getitem__),
                         daily_grid_energy_cost(0.4, 33.7, 0.25, 0.15))

    def test_rename_does_not_change_id_and_new_names_do_not_reuse_history(self):
        plan = custom(tariff("cheap", "00:00-00:00"))
        draft = plan.as_dict()
        draft["tariffs"][0]["name"] = "New name"
        renamed = TariffPlan.from_dict(draft)
        self.assertEqual(plan.tariffs[0].meter_id, renamed.tariffs[0].meter_id)
        self.assertEqual(new_tariff_id("Cheap", {"cheap"}), "cheap_2")
        self.assertEqual(new_tariff_id("Peak", set()), "peak_2")

    def test_switching_unfinished_presets_does_not_create_retired_empty_meters(self):
        draft = choose_model({"model": "custom", "tariffs": []}, "dual")
        draft = choose_model(draft, "single")
        self.assertEqual([t["id"] for t in draft["tariffs"]], ["flat"])

    def test_retired_empty_meter_does_not_require_live_price(self):
        plan = custom(tariff("active", "00:00-00:00"), tariff("retired", "00:00-00:00", active=False))
        def read_price(entity_id):
            self.assertEqual(entity_id, "sensor.price_active")
            return 0.3
        self.assertEqual(daily_cost(plan, lambda entity_id: 0, read_price), 0)
