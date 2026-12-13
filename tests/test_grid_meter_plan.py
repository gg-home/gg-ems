"""Regression tests for per-installation grid meter migration preflight."""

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

from ems.grid_meter_plan import (
    grid_rename_specs, plan_grid_transfer, validate_meter_configuration,
)


class GridMeterMigrationTests(unittest.TestCase):
    def setUp(self):
        self.legacy = {
            "grid_peak_energy_entity": "sensor.house_a_day",
            "grid_offpeak_energy_entity": "sensor.house_a_night",
            "grid_tariff_selector_entity": "select.house_a_tariff",
        }
        self.specs = grid_rename_specs(self.legacy)
        self.entries = {
            spec.old_id: SimpleNamespace(
                id=f"uuid-{index}", entity_id=spec.old_id,
                platform="utility_meter", config_entry_id="old",
                unique_id=f"original-{index}",
            )
            for index, spec in enumerate(self.specs)
        }
        self.ids = {key: value.id for key, value in self.entries.items()}
        self.registry = Mock()
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup
        self.states = Mock()
        self.states.async_available.return_value = True

    def lookup(self, domain, platform, unique_id):
        return next((e.entity_id for e in self.entries.values()
                     if e.entity_id.startswith(f"{domain}.")
                     and e.platform == platform and e.unique_id == unique_id), None)

    def plan(self, loaded=()):
        return plan_grid_transfer(self.specs, self.ids, self.registry, self.states,
                                  loaded, "ems-entry")

    def test_instance_specific_names(self):
        self.assertEqual(self.plan(), (self.specs, ()))
        other = grid_rename_specs({
            key: value.replace("house_a", "different_house")
            for key, value in self.legacy.items()
        })
        self.assertNotEqual([s.old_id for s in self.specs], [s.old_id for s in other])
        self.assertEqual([s.new_id for s in self.specs], [s.new_id for s in other])

    def test_loaded_missing_and_collision_fail_closed(self):
        spec = self.specs[0]
        with self.assertRaisesRegex(ValueError, "loaded"):
            self.plan((spec.old_id,))
        self.entries[spec.new_id] = SimpleNamespace(
            id="unrelated", entity_id=spec.new_id, platform="other",
            config_entry_id="other", unique_id="other",
        )
        with self.assertRaisesRegex(ValueError, "occupied"):
            self.plan()
        self.entries.pop(spec.new_id)
        self.entries.pop(spec.old_id)
        with self.assertRaisesRegex(ValueError, "missing"):
            self.plan()

    def test_resume_after_platform_transfer_and_rename(self):
        spec = self.specs[0]
        original = self.entries[spec.old_id]
        original.platform = "ems"
        original.config_entry_id = "ems-entry"
        original.unique_id = spec.new_unique_id
        self.assertEqual(self.plan(), (self.specs, ()))
        self.entries.pop(spec.old_id)
        original.entity_id = spec.new_id
        self.entries[spec.new_id] = original
        self.assertEqual(self.plan(), (self.specs[1:], self.specs[:1]))

    def test_different_uuid_is_not_a_completed_migration(self):
        self.entries[self.specs[0].old_id].id = "replacement"
        with self.assertRaises(ValueError):
            self.plan()

    def test_meter_configuration_validation(self):
        self.assertEqual(validate_meter_configuration({"cycle": "daily"}), {
            "periodically_resetting": True, "always_available": False,
        })
        self.assertEqual(validate_meter_configuration({
            "cycle": "daily", "periodically_resetting": False, "always_available": True,
        }), {"periodically_resetting": False, "always_available": True})
        for settings in ({"cycle": "monthly"}, {"cycle": "daily", "delta_values": True},
                         {"cycle": "daily", "offset": 1},
                         {"cycle": "daily", "net_consumption": True}):
            with self.assertRaises(ValueError):
                validate_meter_configuration(settings)
