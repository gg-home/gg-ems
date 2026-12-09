"""Regression tests for stored battery values and legacy migration."""

from pathlib import Path
from types import ModuleType
import sys
import unittest

if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")
    ]
    sys.modules["ems"] = package

from ems.battery_settings import BATTERY_SETTINGS, resolve_battery_settings
from ems.calculations import usable_capacity


class BatterySettingsTests(unittest.TestCase):
    def test_numeric_settings_do_not_read_helpers(self):
        def unexpected_read(entity_id):
            self.fail(f"Unexpected helper read: {entity_id}")

        values = resolve_battery_settings(
            {"battery_total_capacity": 32.34, "battery_empty_percentage": 15},
            unexpected_read,
        )
        self.assertEqual(usable_capacity(*values.values()), 27.49)

    def test_migration_uses_selected_helper_and_legacy_default(self):
        states = {
            "input_number.custom_capacity": "48.25",
            "input_number.ems_battery_empty_percentage": "20",
        }
        values = resolve_battery_settings(
            {"battery_total_capacity_entity": "input_number.custom_capacity"},
            states.get,
        )
        self.assertEqual(values, {
            "battery_total_capacity": 48.25, "battery_empty_percentage": 20,
        })

    def test_saved_numeric_value_takes_precedence(self):
        values = resolve_battery_settings(
            {"battery_total_capacity": 30, "battery_empty_percentage": 0},
            lambda _: "99",
        )
        self.assertEqual(values, {
            "battery_total_capacity": 30, "battery_empty_percentage": 0,
        })

    def test_missing_or_invalid_values_are_not_replaced(self):
        for value in (None, "unknown", "unavailable", "nan", "inf", -1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                resolve_battery_settings({}, lambda _: value)
        with self.assertRaises(ValueError):
            BATTERY_SETTINGS[1].validate(51)
