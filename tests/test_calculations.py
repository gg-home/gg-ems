"""Regression tests for EMS calculations."""

from datetime import datetime
from pathlib import Path
import sys
import types
import unittest
from zoneinfo import ZoneInfo

# Load only the pure modules, without requiring a Home Assistant installation.
package = types.ModuleType("ems")
package.__path__ = [str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")]
sys.modules["ems"] = package
from ems import calculations as calc


class CalculationTests(unittest.TestCase):
    def test_usable_capacity(self):
        self.assertEqual(calc.usable_capacity(32.34, 15), 27.49)

    def test_night_charge_branches(self):
        self.assertEqual(calc.night_charge_target(27.49, 20, 15, 3, 20, 90, 1, 15), 82.7)
        self.assertEqual(calc.night_charge_target(25, 90, 0, 5, 100, 90, 1, 15), 35)
        self.assertEqual(calc.night_charge_target(25, 20, 30, 5, 0, 90, 1, 15), 100)
        self.assertEqual(calc.night_charge_target(25, 95, 5, 0, 10, 90, 1, 15), 95)
        # Preserve branch ordering, even if the pre-PV buffer exceeds 100%.
        self.assertEqual(calc.night_charge_target(10, 20, 0, 12, 100, 90, 1, 15), 135)

    def test_charge_energy(self):
        self.assertAlmostEqual(calc.required_night_energy(20, 80), 0.6 * 27.49 / 0.92)
        self.assertEqual(calc.required_night_energy(90, 80), 0)
        self.assertEqual(calc.required_charge_hours(15), 3)

    def test_tariffs_and_charge_window(self):
        tz = ZoneInfo("Europe/Sofia")
        for month, start, end in [(1, 22, 6), (7, 23, 7)]:
            self.assertFalse(calc.is_offpeak(datetime(2026, month, 10, start - 1, 59, tzinfo=tz)))
            self.assertTrue(calc.is_offpeak(datetime(2026, month, 10, start, tzinfo=tz)))
            self.assertTrue(calc.is_offpeak(datetime(2026, month, 10, end - 1, 59, tzinfo=tz)))
            self.assertFalse(calc.is_offpeak(datetime(2026, month, 10, end, tzinfo=tz)))
            self.assertTrue(calc.is_smart_charge_window(datetime(2026, month, 10, 0, tzinfo=tz)))
            self.assertFalse(calc.is_smart_charge_window(datetime(2026, month, 10, 6, tzinfo=tz)))

    def test_pv_hysteresis(self):
        self.assertFalse(calc.pv_window_state(False, 1000, False))
        self.assertTrue(calc.pv_window_state(False, 1001, False))
        self.assertTrue(calc.pv_window_state(False, 0, True))
        self.assertTrue(calc.pv_window_state(True, 800, False))
        self.assertFalse(calc.pv_window_state(True, 799, False))
        self.assertTrue(calc.pv_window_state(True, 0, True))
        self.assertTrue(calc.sun_in_window(10, 100))
        self.assertTrue(calc.sun_in_window(10, 270))
        self.assertFalse(calc.sun_in_window(9.9, 180))

    def test_all_pv_tariffs(self):
        self.assertEqual(calc.pv_tariff(False, False, 179), "non_pv_peak_pre_pv")
        self.assertEqual(calc.pv_tariff(False, False, 180), "non_pv_peak")
        self.assertEqual(calc.pv_tariff(True, False, 180), "pv_peak")
        self.assertEqual(calc.pv_tariff(True, True, 180), "pv_offpeak")
        self.assertEqual(calc.pv_tariff(False, True, 180), "non_pv_offpeak")

    def test_house_power(self):
        cases = (
            (1222.333, 6.667, -171.083, 1057.917),
            (0, 6000, -5000, 1000),
            (0, 0, 2000, 2000),
            (5000, -3000, 0, 2000),
            (1848.083, 2408, 4.667, 4260.75),
        )
        for pv, grid, battery, expected in cases:
            with self.subTest(pv=pv, grid=grid, battery=battery):
                self.assertAlmostEqual(calc.house_power(pv, grid, battery), expected)

    def test_energy_allocation(self):
        self.assertEqual(calc.essential_load(500, 600), 0)
        self.assertEqual(calc.essential_load(1000, 200), 800)
        self.assertEqual(calc.battery_energy_needed(25, 20, 100), 20)
        self.assertEqual(calc.battery_energy_needed(25, 100, 90), 0)
        self.assertEqual(calc.discretionary_energy(25, 10, 8), 7)
        self.assertEqual(calc.discretionary_energy(5, 10, 8), 0)


    def test_weighted_energy_estimate(self):
        self.assertEqual(calc.weighted_energy_estimate(10, 20), 13.0)
        self.assertEqual(calc.weighted_energy_estimate(0, 20), 6.0)
        self.assertEqual(calc.weighted_energy_estimate(10, 0), 7.0)
        self.assertEqual(calc.weighted_energy_estimate(0, 0), 0.0)
        self.assertEqual(calc.weighted_energy_estimate(12.345, 19.876), 14.6)


    def test_daily_grid_energy_cost(self):
        self.assertEqual(calc.daily_grid_energy_cost(10, 5, 0.25, 0.15), 3.25)
        self.assertEqual(calc.daily_grid_energy_cost(0, 0, 0.25, 0.15), 0)
        self.assertEqual(calc.daily_grid_energy_cost(1.23, 4.56, 0.123, 0.098), 0.6)


if __name__ == "__main__":
    unittest.main()
