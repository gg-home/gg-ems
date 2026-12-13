"""Regression tests for the one-time native naming upgrade."""

from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
import unittest
from unittest.mock import Mock

if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")
    ]
    sys.modules["ems"] = package

from ems.const import DAILY_COST, NIGHT_TARGET, WEIGHTED_ESTIMATES, YESTERDAY_SENSORS
from ems.meter_specs import METER_ENTITIES, PV_TARIFFS, TARIFF_NAMES, GRID_METER_ENTITIES, GRID_TARIFFS
from ems.statistics_specs import STATISTICS_SENSORS
from ems.naming import (
    RENAMES, PV_TARIFF_RENAMES, expected_metadata, metadata_conflicts,
    metadata_mismatches, rename_plan,
)


class NamingTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.states = Mock()
        self.states.async_available.return_value = True
        self.entries = {
            spec.old_id: SimpleNamespace(
                entity_id=spec.old_id, platform="ems", config_entry_id="entry",
                unique_id=spec.old_unique_id, id=f"uuid-{index}",
            )
            for index, spec in enumerate(RENAMES)
        }
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((entry.entity_id for entry in self.entries.values()
                     if entry.entity_id.startswith(f"{domain}.")
                     and entry.platform == platform and entry.unique_id == unique_id), None)

    def complete(self, spec):
        entry = self.entries.pop(spec.old_id)
        entry.entity_id = spec.new_id
        entry.unique_id = spec.new_unique_id
        self.entries[spec.new_id] = entry

    def test_exact_scope_and_native_specs(self):
        self.assertEqual(len(RENAMES), 34)
        self.assertEqual(len({s.old_id for s in RENAMES}), 34)
        self.assertEqual(len({s.new_id for s in RENAMES}), 34)
        self.assertFalse({s.old_id for s in RENAMES} & {s.new_id for s in RENAMES})
        self.assertTrue(all(s.name.startswith("EMS ") and "_" not in s.name for s in RENAMES))
        expected = {s.entity_id for s in METER_ENTITIES if s.domain == "sensor" and s not in GRID_METER_ENTITIES}
        expected.update(s.entity_id for s in (*YESTERDAY_SENSORS, *STATISTICS_SENSORS, *WEIGHTED_ESTIMATES))
        expected.update((DAILY_COST.entity_id, NIGHT_TARGET,
                         "sensor.ems_battery_night_charge_required_energy",
                         "sensor.ems_battery_night_charge_required_hours",
                         "sensor.ems_essential_energy_remaining_pv_peak"))
        self.assertEqual({s.new_id for s in RENAMES}, expected)
        self.assertEqual(tuple(PV_TARIFF_RENAMES.values()), PV_TARIFFS)
        self.assertEqual(set(TARIFF_NAMES), set(PV_TARIFFS) | set(GRID_TARIFFS))
        self.assertEqual(PV_TARIFF_RENAMES["pv_offpeek"], "pv_offpeak")
        self.assertEqual(PV_TARIFF_RENAMES["non_pv_peek_pre_pv"], "non_pv_peak_pre_pv")

    def test_original_and_partial_registry(self):
        self.assertEqual(rename_plan(self.registry, self.states, {}, "entry"), (RENAMES, ()))
        self.complete(RENAMES[0])
        self.assertEqual(rename_plan(self.registry, self.states, {}, "entry"),
                         (RENAMES[1:], RENAMES[:1]))
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity.assert_not_called()

    def test_conflicts_and_missing_entities(self):
        spec = RENAMES[0]
        self.entries[spec.new_id] = SimpleNamespace(
            entity_id=spec.new_id, platform="other", config_entry_id="other",
            unique_id="other",
        )
        with self.assertRaisesRegex(ValueError, "occupied"):
            rename_plan(self.registry, self.states, {}, "entry")
        self.entries.pop(spec.new_id)
        with self.assertRaisesRegex(ValueError, "loaded"):
            rename_plan(self.registry, self.states, {spec.old_id}, "entry")
        self.entries.pop(spec.old_id)
        with self.assertRaisesRegex(ValueError, "Missing"):
            rename_plan(self.registry, self.states, {}, "entry")

    def test_recorder_metadata_preservation_and_resume(self):
        first, second = RENAMES[:2]
        before = {first.old_id: 123, second.old_id: 456}
        self.assertEqual(metadata_conflicts((first,), (second,), before), ())
        expected = expected_metadata((first,), (second,), before)
        self.assertEqual(expected, {first.new_id: 123, second.new_id: 456})
        self.assertEqual(metadata_mismatches(expected, expected), ())
        self.assertEqual(metadata_mismatches(expected, {first.new_id: 999}), (first.new_id, second.new_id))
        self.assertEqual(metadata_conflicts((first,), (), {first.new_id: 999}), (first.new_id,))
        self.assertEqual(metadata_conflicts((), (second,), {second.old_id: 1, second.new_id: 2}), (second.new_id,))
        self.assertEqual(expected_metadata((), (second,), {second.new_id: 456}), {second.new_id: 456})
