"""Regression tests for the six rolling statistics identities and preflight."""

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

from ems.statistics_specs import STATISTICS_SENSORS
from ems.statistics_migration import legacy_statistics_yaml_ids, statistics_transfer_plan


class StatisticsMigrationTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.entries = {
            spec.entity_id: SimpleNamespace(
                platform="statistics", unique_id=spec.legacy_unique_id,
                config_entry_id=None
            )
            for spec in STATISTICS_SENSORS
        }
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((
            entity_id for entity_id, entry in self.entries.items()
            if entity_id.startswith(f"{domain}.")
            and entry.platform == platform and entry.unique_id == unique_id
        ), None)

    def test_exact_legacy_settings(self):
        expected = (
            ("load_energy_non_pv_peek_pre_pv_7d_max", "sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv", "value_max", 7, "load_energy_non_pv_peek_pre_pv_7d_max"),
            ("load_energy_non_pv_peek_pre_pv_7d_mean", "sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv", "mean", 7, "load_energy_non_pv_peek_pre_pv_7d_mean"),
            ("essential_load_energy_pv_peek_7d_max", "sensor.ems_essential_load_energy_yesterday_pv_peek", "value_max", 7, "essential_load_energy_pv_peek_7d_max"),
            ("essential_load_energy_pv_peek_7d_mean", "sensor.ems_essential_load_energy_yesterday_pv_peek", "mean", 7, "essential_load_energy_pv_peek_7d_mean"),
            ("load_energy_non_pv_peek_pre_pv_3d_max", "sensor.ems_load_energy_yesterday_non_pv_peek_pre_pv", "value_max", 3, "load_energy_non_pv_peek_pre_pv_3d_max"),
            ("load_energy_pv_peek_3d_mean", "sensor.ems_load_energy_daily_pv_peek", "mean", 3, "load_energy_daily_pv_peek_3d_mean"),
        )
        self.assertEqual(
            tuple((s.key, s.source, s.characteristic, s.max_age_days, s.legacy_unique_id)
                  for s in STATISTICS_SENSORS),
            expected,
        )
        self.assertTrue(all(s.entity_id == f"sensor.ems_{s.key}" for s in STATISTICS_SENSORS))

    def test_eligible_renamed_entries(self):
        self.assertEqual(statistics_transfer_plan(self.registry, {}, "ems"), STATISTICS_SENSORS)
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity_platform.assert_not_called()

    def test_unrenamed_loaded_or_ui_helper_rejected(self):
        spec = STATISTICS_SENSORS[-1]
        with self.assertRaisesRegex(ValueError, "Remove the YAML"):
            statistics_transfer_plan(self.registry, {spec.entity_id}, "ems")
        old_id = f"sensor.{spec.key}"
        self.entries[old_id] = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Rename"):
            statistics_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = self.entries.pop(old_id)
        self.entries[spec.entity_id].config_entry_id = "helper"
        with self.assertRaisesRegex(ValueError, "not the expected YAML"):
            statistics_transfer_plan(self.registry, {}, "ems")

    def test_partial_or_duplicate_registry_rejected(self):
        spec = STATISTICS_SENSORS[0]
        entry = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Missing statistics"):
            statistics_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = entry
        self.entries[spec.entity_id + "_2"] = SimpleNamespace(
            platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
        )
        with self.assertRaisesRegex(ValueError, "Native EMS identity already exists"):
            statistics_transfer_plan(self.registry, {}, "ems")

    def test_fresh_and_completed_installation(self):
        self.entries.clear()
        self.assertEqual(statistics_transfer_plan(self.registry, {}, "ems"), ())
        for spec in STATISTICS_SENSORS:
            self.entries[spec.entity_id] = SimpleNamespace(
                platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
            )
        self.assertEqual(statistics_transfer_plan(self.registry, {}, "ems"), ())

    def test_legacy_yaml_detection_uses_actual_unique_ids(self):
        key = STATISTICS_SENSORS[-1].legacy_unique_id
        config = {"sensor other": [
            {"platform": "statistics", "unique_id": key},
            {"platform": "statistics", "unique_id": "unrelated"},
            {"platform": "integration", "unique_id": STATISTICS_SENSORS[0].legacy_unique_id},
        ]}
        self.assertEqual(legacy_statistics_yaml_ids(config), {key})
