"""Regression tests for reporting every native entity ID conflict."""

from pathlib import Path
from types import ModuleType, SimpleNamespace
import sys
import unittest
from unittest.mock import Mock

# Load the pure migration check without requiring Home Assistant.
if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")
    ]
    sys.modules["ems"] = package

from ems.migration import entity_id_conflicts


class EntityIdConflictTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.registry.async_get_entity_id.return_value = None
        self.registry.async_get.return_value = None
        self.states = Mock()
        self.states.get.return_value = None

    def test_reports_all_conflicts_and_ignores_native_entities(self):
        ids = (
            "sensor.ems_excluded_energy_yesterday",
            "sensor.ems_battery_usable_capacity",
            "sensor.ems_grid_cost_rate",
            "binary_sensor.ems_pv_hours_window",
        )
        entries = {
            ids[0]: SimpleNamespace(platform="template"),
            ids[1]: SimpleNamespace(platform="template"),
            ids[2]: SimpleNamespace(platform="ems"),
        }
        self.registry.async_get.side_effect = entries.get
        self.states.get.side_effect = lambda entity: object() if entity == ids[3] else None

        message = entity_id_conflicts(ids, self.registry, self.states)

        self.assertIn(", ".join((ids[0], ids[1], ids[3])), message)
        self.assertNotIn(ids[2], message)
        self.assertEqual(self.registry.async_get.call_count, len(ids))
        self.registry.async_remove.assert_not_called()

    def test_renamed_native_entities_are_reported_separately(self):
        expected = "sensor.ems_battery_usable_capacity"
        actual = "sensor.ems_battery_usable_capacity_2"
        self.registry.async_get_entity_id.return_value = actual
        self.registry.async_get.return_value = SimpleNamespace(platform="template")

        message = entity_id_conflicts((expected,), self.registry, self.states)

        self.assertIn("Legacy entity IDs still occupied", message)
        self.assertIn("Restore native EMS entity IDs (rename, do not delete)", message)
        self.assertIn(f"{actual} -> {expected}", message)
        self.registry.async_remove.assert_not_called()

    def test_no_conflict_returns_none(self):
        self.registry.async_get.return_value = SimpleNamespace(platform="ems")
        self.assertIsNone(
            entity_id_conflicts(("sensor.ems_grid_cost_rate",), self.registry, self.states)
        )

    def test_free_id_returns_none(self):
        self.assertIsNone(
            entity_id_conflicts(("sensor.ems_grid_cost_rate",), self.registry, self.states)
        )
