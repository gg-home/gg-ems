"""Regression tests for native EMS identities and accounting settings."""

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

from ems.const import (
    DAILY_COST, ENERGY_INTEGRATORS, FINANCIAL_INTEGRATORS, SEASON_MODE_ENTITY_ID,
    SEASON_MODES, WEIGHTED_ESTIMATES, YESTERDAY_SENSORS,
)
from ems.meter_specs import METERS, METER_ENTITIES, METER_SELECTORS, PV_TARIFFS, GRID_METER, GRID_METER_ENTITIES, GRID_TARIFFS
from ems.statistics_specs import STATISTICS_SENSORS
from ems.device_specs import (
    BATTERY, CONSUMPTION, CONTROLLER, DEVICE_NAMES, ECONOMICS, GRID, SOLAR,
)


class EntitySpecificationTests(unittest.TestCase):
    def test_energy_and_financial_integrators(self):
        expected = (
            ("essential_load_energy", "sensor.ems_essential_load_power", "trapezoidal", 3, "k", 1),
            ("non_essential_load_energy", "ems_config:non_essential_load_power", "trapezoidal", 3, "k", 1),
            ("energy_savings_lifetime", "sensor.ems_instant_savings_rate", "left", 2, None, None),
            ("grid_cost_lifetime", "sensor.ems_grid_cost_rate", "left", 2, None, None),
            ("grid_reference_cost_lifetime", "sensor.ems_grid_reference_cost_rate", "left", 2, None, None),
        )
        self.assertEqual(tuple(
            (s.key, s.source, s.method, s.round_digits, s.unit_prefix, s.max_sub_interval_minutes)
            for s in (*ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS)
        ), expected)

    def test_meter_scope_and_tariff_options(self):
        self.assertEqual(PV_TARIFFS, (
            "pv_peak", "pv_offpeak", "non_pv_peak", "non_pv_peak_pre_pv", "non_pv_offpeak",
        ))
        self.assertEqual(len(METERS), 5)
        self.assertEqual(len(METER_ENTITIES), 22)
        self.assertEqual(sum(s.domain == "sensor" for s in METER_ENTITIES), 18)
        self.assertEqual(METER_ENTITIES[0].entity_id, "sensor.ems_pv_energy_daily")
        self.assertEqual(METER_SELECTORS, (
            "select.ems_load_energy_daily", "select.ems_essential_load_energy_daily",
            "select.ems_non_essential_load_energy_daily",
        ))
        self.assertTrue(all(m.tariffs == PV_TARIFFS for m in METERS[1:-1]))
        self.assertEqual(GRID_TARIFFS, ("peak", "offpeak"))
        self.assertEqual(GRID_METER.source, "ems_config:total_grid_import_energy")
        self.assertEqual(GRID_METER.device_key, GRID)
        self.assertEqual(tuple(s.entity_id for s in GRID_METER_ENTITIES), (
            "select.ems_grid_energy_daily",
            "sensor.ems_grid_energy_daily_peak",
            "sensor.ems_grid_energy_daily_offpeak",
        ))
        self.assertNotIn(GRID_METER.selector_id, METER_SELECTORS)
        self.assertTrue(all("pool" not in s.entity_id for s in METER_ENTITIES))

    def test_statistics_settings(self):
        expected = (
            ("load_energy_non_pv_peak_pre_pv_7d_max", "sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv", "value_max", 7),
            ("load_energy_non_pv_peak_pre_pv_7d_mean", "sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv", "mean", 7),
            ("essential_load_energy_pv_peak_7d_max", "sensor.ems_essential_load_energy_yesterday_pv_peak", "value_max", 7),
            ("essential_load_energy_pv_peak_7d_mean", "sensor.ems_essential_load_energy_yesterday_pv_peak", "mean", 7),
            ("load_energy_non_pv_peak_pre_pv_3d_max", "sensor.ems_load_energy_yesterday_non_pv_peak_pre_pv", "value_max", 3),
            ("load_energy_pv_peak_3d_mean", "sensor.ems_load_energy_daily_pv_peak", "mean", 3),
        )
        self.assertEqual(tuple(
            (s.key, s.source, s.characteristic, s.max_age_days) for s in STATISTICS_SENSORS
        ), expected)

    def test_derived_sensor_sources(self):
        self.assertEqual(len(YESTERDAY_SENSORS), 5)
        for spec in YESTERDAY_SENSORS:
            self.assertEqual(spec.source, spec.entity_id.replace("_yesterday_", "_daily_"))
        self.assertEqual(len(WEIGHTED_ESTIMATES), 2)
        for spec in WEIGHTED_ESTIMATES:
            self.assertEqual(spec.mean_source, spec.entity_id.replace("_p90", "_mean"))
            self.assertEqual(spec.max_source, spec.entity_id.replace("_p90", "_max"))
        self.assertEqual(DAILY_COST.entity_id, "sensor.ems_grid_cost_daily")
        self.assertEqual(SEASON_MODE_ENTITY_ID, "select.ems_season_mode")
        self.assertEqual(SEASON_MODES, ("Winter", "Summer"))

    def test_unique_stable_native_ids(self):
        specs = (
            *ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS, *METER_ENTITIES,
            *STATISTICS_SENSORS, *YESTERDAY_SENSORS, *WEIGHTED_ESTIMATES, DAILY_COST,
        )
        ids = [spec.entity_id for spec in specs]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(spec.unique_id.startswith("ems_") for spec in specs))
        self.assertTrue(all(spec.entity_id.split(".", 1)[1] == spec.unique_id for spec in specs))

    def test_logical_device_specs_use_known_responsibilities(self):
        self.assertEqual(len(DEVICE_NAMES), 6)
        self.assertEqual(set(DEVICE_NAMES.values()), {
            "EMS Controller", "EMS Battery", "EMS Solar", "EMS Grid",
            "EMS Consumption", "EMS Economics",
        })
        self.assertEqual(
            tuple(spec.device_key for spec in (*ENERGY_INTEGRATORS, *FINANCIAL_INTEGRATORS)),
            (CONSUMPTION, CONSUMPTION, ECONOMICS, ECONOMICS, ECONOMICS),
        )
        self.assertEqual(
            tuple(meter.device_key for meter in METERS),
            (SOLAR, CONSUMPTION, CONSUMPTION, CONSUMPTION, GRID),
        )
        self.assertTrue(all(spec.device_key == CONSUMPTION for spec in STATISTICS_SENSORS))
        self.assertEqual(
            {CONTROLLER, BATTERY, SOLAR, GRID, CONSUMPTION, ECONOMICS},
            set(DEVICE_NAMES),
        )
