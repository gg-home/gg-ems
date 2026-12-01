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

from ems.const import ENERGY_INTEGRATORS, YESTERDAY_SENSORS, SEASON_MODES, WEIGHTED_ESTIMATES, FINANCIAL_INTEGRATORS, DAILY_COST
from ems.migration import (
    energy_transfer_plan, entity_id_conflicts, legacy_energy_yaml_ids, valid_energy_restore,
    legacy_yesterday_yaml_ids, yesterday_transfer_plan,
    legacy_weighted_estimate_yaml_ids, weighted_estimate_transfer_plan,
    financial_transfer_plan, daily_cost_transfer_plan, transfer_integrator_entry,
)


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


class EnergyTransferTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.entries = {
            spec.entity_id: SimpleNamespace(
                platform="integration", unique_id=spec.key, config_entry_id=None
            )
            for spec in ENERGY_INTEGRATORS
        }
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((
            entity_id for entity_id, entry in self.entries.items()
            if entity_id.startswith(f"{domain}.")
            and entry.platform == platform and entry.unique_id == unique_id
        ), None)

    def test_both_renamed_legacy_entries_are_eligible(self):
        self.assertEqual(energy_transfer_plan(self.registry, {}), ENERGY_INTEGRATORS)
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity_platform.assert_not_called()

    def test_active_entity_blocks_entire_plan(self):
        with self.assertRaisesRegex(ValueError, "Remove the YAML definition"):
            energy_transfer_plan(self.registry, {ENERGY_INTEGRATORS[1].entity_id})

    def test_original_id_requires_rename(self):
        spec = ENERGY_INTEGRATORS[0]
        self.entries[f"sensor.{spec.key}"] = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Rename"):
            energy_transfer_plan(self.registry, {})

    def test_ui_helper_not_transferred(self):
        self.entries[ENERGY_INTEGRATORS[0].entity_id].config_entry_id = "helper"
        with self.assertRaisesRegex(ValueError, "not the expected legacy"):
            energy_transfer_plan(self.registry, {})

    def test_duplicate_native_unique_id_rejected(self):
        spec = ENERGY_INTEGRATORS[0]
        self.entries[spec.entity_id + "_2"] = SimpleNamespace(
            platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
        )
        with self.assertRaisesRegex(ValueError, "Native EMS identity already exists"):
            energy_transfer_plan(self.registry, {})

    def test_new_and_already_migrated_entries_not_transferred(self):
        self.entries.clear()
        self.assertEqual(energy_transfer_plan(self.registry, {}), ())
        for spec in ENERGY_INTEGRATORS:
            self.entries[spec.entity_id] = SimpleNamespace(
                platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
            )
        self.assertEqual(energy_transfer_plan(self.registry, {}), ())

    def test_yaml_check_includes_named_sensor_blocks_only_for_legacy_integrals(self):
        config = {
            "sensor": [{"platform": "integration", "unique_id": "essential_load_energy"}],
            "sensor other": [
                {"platform": "integration", "unique_id": "non_essential_load_energy"},
                {"platform": "integration", "unique_id": "ems_grid_cost_lifetime"},
                {"platform": "statistics", "unique_id": "essential_load_energy"},
            ],
        }
        self.assertEqual(legacy_energy_yaml_ids(config), {
            "essential_load_energy", "non_essential_load_energy"
        })
        self.assertEqual(legacy_energy_yaml_ids({"sensor": config["sensor other"][1:]}), set())

    def test_valid_restore_accepts_zero_and_unavailable_with_last_valid_total(self):
        spec = ENERGY_INTEGRATORS[0]
        data = SimpleNamespace(
            native_unit_of_measurement="kWh", source_entity=spec.source,
            native_value=0, last_valid_state="0",
        )
        self.assertTrue(valid_energy_restore(data, spec.source))
        data.native_value = None
        data.last_valid_state = "1234.567"
        self.assertTrue(valid_energy_restore(data, spec.source))

    def test_invalid_restore_is_rejected(self):
        spec = ENERGY_INTEGRATORS[0]
        data = SimpleNamespace(
            native_unit_of_measurement="kWh", source_entity=spec.source,
            native_value="NaN", last_valid_state="12",
        )
        self.assertFalse(valid_energy_restore(data, spec.source))
        data.native_value = "12"
        data.last_valid_state = "Infinity"
        self.assertFalse(valid_energy_restore(data, spec.source))
        data.last_valid_state = "12"
        data.native_unit_of_measurement = "Wh"
        self.assertFalse(valid_energy_restore(data, spec.source))
        data.native_unit_of_measurement = "kWh"
        self.assertFalse(valid_energy_restore(data, "sensor.other"))
        self.assertFalse(valid_energy_restore(None, spec.source))


class YesterdayTransferTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.entries = {
            spec.entity_id: SimpleNamespace(
                platform="template", unique_id=spec.key, config_entry_id=None
            )
            for spec in YESTERDAY_SENSORS
        }
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((
            entity_id for entity_id, entry in self.entries.items()
            if entity_id.startswith(f"{domain}.")
            and entry.platform == platform and entry.unique_id == unique_id
        ), None)

    def test_exact_scope(self):
        self.assertEqual(len(YESTERDAY_SENSORS), 5)
        self.assertTrue(all("pool" not in spec.entity_id for spec in YESTERDAY_SENSORS))
        self.assertTrue(all(spec.source.startswith("sensor.ems_") for spec in YESTERDAY_SENSORS))
        self.assertEqual(SEASON_MODES, ("Winter", "Summer"))

    def test_all_renamed_templates_eligible(self):
        self.assertEqual(
            yesterday_transfer_plan(self.registry, {}, "ems"), YESTERDAY_SENSORS
        )
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity_platform.assert_not_called()

    def test_loaded_or_unrenamed_template_blocks_plan(self):
        spec = YESTERDAY_SENSORS[0]
        with self.assertRaisesRegex(ValueError, "Remove the YAML template"):
            yesterday_transfer_plan(self.registry, {spec.entity_id}, "ems")
        self.entries[f"sensor.{spec.key}"] = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Rename"):
            yesterday_transfer_plan(self.registry, {}, "ems")

    def test_partial_or_duplicate_registry_rejected(self):
        spec = YESTERDAY_SENSORS[0]
        entry = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Missing yesterday sensor registry"):
            yesterday_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = entry
        self.entries[spec.entity_id + "_2"] = SimpleNamespace(
            platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
        )
        with self.assertRaisesRegex(ValueError, "Native EMS identity already exists"):
            yesterday_transfer_plan(self.registry, {}, "ems")

    def test_ui_template_not_transferred(self):
        self.entries[YESTERDAY_SENSORS[0].entity_id].config_entry_id = "helper"
        with self.assertRaisesRegex(ValueError, "not the expected YAML"):
            yesterday_transfer_plan(self.registry, {}, "ems")

    def test_fresh_and_already_migrated_entries_not_transferred(self):
        self.entries.clear()
        self.assertEqual(yesterday_transfer_plan(self.registry, {}, "ems"), ())
        for spec in YESTERDAY_SENSORS:
            self.entries[spec.entity_id] = SimpleNamespace(
                platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
            )
        self.assertEqual(yesterday_transfer_plan(self.registry, {}, "ems"), ())

    def test_legacy_yaml_detection_leaves_pool_and_estimates_untouched(self):
        key = YESTERDAY_SENSORS[0].key
        config = {"template": [{"sensor": [
            {"unique_id": key},
            {"unique_id": "yard0_pool_heatpump_energy_yesterday"},
            {"unique_id": "load_energy_non_pv_peek_pre_pv_7d_p90"},
        ]}]}
        self.assertEqual(legacy_yesterday_yaml_ids(config), {key})
        self.assertEqual(legacy_yesterday_yaml_ids({"template other": config["template"]}), {key})


class WeightedEstimateTransferTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.entries = {
            spec.entity_id: SimpleNamespace(
                platform="template", unique_id=spec.key, config_entry_id=None
            )
            for spec in WEIGHTED_ESTIMATES
        }
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((
            entity_id for entity_id, entry in self.entries.items()
            if entity_id.startswith(f"{domain}.")
            and entry.platform == platform and entry.unique_id == unique_id
        ), None)

    def test_exact_sources_and_scope(self):
        self.assertEqual(len(WEIGHTED_ESTIMATES), 2)
        for spec in WEIGHTED_ESTIMATES:
            self.assertEqual(spec.mean_source, spec.entity_id.replace("_p90", "_mean"))
            self.assertEqual(spec.max_source, spec.entity_id.replace("_p90", "_max"))

    def test_renamed_unloaded_templates_eligible(self):
        self.assertEqual(
            weighted_estimate_transfer_plan(self.registry, {}, "ems"), WEIGHTED_ESTIMATES
        )
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity_platform.assert_not_called()

    def test_loaded_unrenamed_and_ui_helper_rejected(self):
        spec = WEIGHTED_ESTIMATES[0]
        with self.assertRaisesRegex(ValueError, "Remove the YAML template"):
            weighted_estimate_transfer_plan(self.registry, {spec.entity_id}, "ems")
        old_id = f"sensor.{spec.key}"
        self.entries[old_id] = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Rename"):
            weighted_estimate_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = self.entries.pop(old_id)
        self.entries[spec.entity_id].config_entry_id = "helper"
        with self.assertRaisesRegex(ValueError, "not the expected YAML"):
            weighted_estimate_transfer_plan(self.registry, {}, "ems")

    def test_partial_or_duplicate_registry_rejected(self):
        spec = WEIGHTED_ESTIMATES[0]
        entry = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Missing P90 sensor registry"):
            weighted_estimate_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = entry
        self.entries[spec.entity_id + "_2"] = SimpleNamespace(
            platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
        )
        with self.assertRaisesRegex(ValueError, "Native EMS identity already exists"):
            weighted_estimate_transfer_plan(self.registry, {}, "ems")

    def test_fresh_and_completed_installation(self):
        self.entries.clear()
        self.assertEqual(weighted_estimate_transfer_plan(self.registry, {}, "ems"), ())
        for spec in WEIGHTED_ESTIMATES:
            self.entries[spec.entity_id] = SimpleNamespace(
                platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
            )
        self.assertEqual(weighted_estimate_transfer_plan(self.registry, {}, "ems"), ())

    def test_yaml_detection_only_includes_p90_templates(self):
        key = WEIGHTED_ESTIMATES[0].key
        config = {"template other": [{"sensor": [
            {"unique_id": key},
            {"unique_id": "daily_grid_energy_cost"},
            {"unique_id": YESTERDAY_SENSORS[0].key},
            {"unique_id": "yard0_pool_heatpump_energy_yesterday"},
        ]}]}
        self.assertEqual(legacy_weighted_estimate_yaml_ids(config), {key})


class FinancialTransferTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.entries = {
            spec.entity_id: SimpleNamespace(
                platform="integration", unique_id=spec.legacy_unique_id, config_entry_id=None
            )
            for spec in FINANCIAL_INTEGRATORS
        }
        self.entries[DAILY_COST.entity_id] = SimpleNamespace(
            platform="template", unique_id=DAILY_COST.key, config_entry_id=None
        )
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((
            entity_id for entity_id, entry in self.entries.items()
            if entity_id.startswith(f"{domain}.")
            and entry.platform == platform and entry.unique_id == unique_id
        ), None)

    def test_exact_legacy_settings(self):
        self.assertEqual(len(FINANCIAL_INTEGRATORS), 3)
        self.assertEqual(FINANCIAL_INTEGRATORS[0].legacy_unique_id, "ems_energy_savings_liefetime")
        self.assertEqual(FINANCIAL_INTEGRATORS[0].unique_id, "ems_energy_savings_lifetime")
        for spec in FINANCIAL_INTEGRATORS:
            self.assertEqual(spec.method, "left")
            self.assertEqual(spec.round_digits, 2)
            self.assertIsNone(spec.unit_prefix)
            self.assertIsNone(spec.max_sub_interval_minutes)
            self.assertEqual(spec.unit, "€")
        self.assertEqual(tuple(s.source for s in FINANCIAL_INTEGRATORS), (
            "sensor.ems_instant_savings_rate", "sensor.ems_grid_cost_rate",
            "sensor.ems_grid_reference_cost_rate",
        ))
        self.assertEqual(DAILY_COST.entity_id, "sensor.ems_daily_grid_energy_cost")

    def test_eligible_entries_preserve_lifetime_ids(self):
        self.assertEqual(financial_transfer_plan(self.registry, {}, "ems"), FINANCIAL_INTEGRATORS)
        self.assertEqual(daily_cost_transfer_plan(self.registry, {}, "ems"), (DAILY_COST,))
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity_platform.assert_not_called()

    def test_loaded_partial_and_duplicate_counter_rejected(self):
        spec = FINANCIAL_INTEGRATORS[0]
        with self.assertRaisesRegex(ValueError, "Remove the YAML"):
            financial_transfer_plan(self.registry, {spec.entity_id}, "ems")
        old = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Missing financial"):
            financial_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = old
        self.entries[spec.entity_id + "_2"] = SimpleNamespace(
            platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
        )
        with self.assertRaisesRegex(ValueError, "Native EMS identity already exists"):
            financial_transfer_plan(self.registry, {}, "ems")

    def test_fresh_and_completed_installation(self):
        self.entries.clear()
        self.assertEqual(financial_transfer_plan(self.registry, {}, "ems"), ())
        for spec in FINANCIAL_INTEGRATORS:
            self.entries[spec.entity_id] = SimpleNamespace(
                platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
            )
        self.assertEqual(financial_transfer_plan(self.registry, {}, "ems"), ())

    def test_financial_yaml_and_restore_validation(self):
        spec = FINANCIAL_INTEGRATORS[0]
        config = {"sensor other": [
            {"platform": "integration", "unique_id": spec.legacy_unique_id},
            {"platform": "integration", "unique_id": ENERGY_INTEGRATORS[0].key},
        ]}
        self.assertEqual(legacy_energy_yaml_ids(config, FINANCIAL_INTEGRATORS), {spec.legacy_unique_id})
        data = SimpleNamespace(native_unit_of_measurement="€", source_entity=spec.source,
                               native_value="-12.34", last_valid_state="-12.34")
        self.assertTrue(valid_energy_restore(data, spec.source, spec.unit))
        self.assertFalse(valid_energy_restore(data, spec.source))
        data.native_value = None
        self.assertTrue(valid_energy_restore(data, spec.source, spec.unit))
        data.last_valid_state = "Infinity"
        self.assertFalse(valid_energy_restore(data, spec.source, spec.unit))

    def test_daily_cost_rename_required(self):
        self.entries["sensor.daily_grid_energy_cost"] = self.entries.pop(DAILY_COST.entity_id)
        with self.assertRaisesRegex(ValueError, "Rename"):
            daily_cost_transfer_plan(self.registry, {}, "ems")


    def test_partial_financial_handover_resumes_without_self_conflict(self):
        def update_platform(entity_id, new_platform, **kwargs):
            old = self.entries[entity_id]
            # Mirror core's unique ID collision check against the OLD platform.
            if "new_unique_id" in kwargs:
                collision = self.lookup("sensor", old.platform, kwargs["new_unique_id"])
                if collision:
                    raise ValueError(f"Unique ID already in use by {collision}")
                old.unique_id = kwargs["new_unique_id"]
            old.platform = new_platform
            old.config_entry_id = kwargs["new_config_entry_id"]

        self.registry.async_update_entity_platform.side_effect = update_platform
        first, *remaining = FINANCIAL_INTEGRATORS
        transfer_integrator_entry(self.registry, first, "ems")
        self.registry.async_update_entity_platform.assert_called_once_with(
            first.entity_id, "ems", new_config_entry_id="ems",
            new_unique_id=first.unique_id,
        )
        self.assertEqual(
            financial_transfer_plan(self.registry, {}, "ems"), tuple(remaining)
        )
        for spec in remaining:
            self.registry.async_update_entity_platform.reset_mock()
            transfer_integrator_entry(self.registry, spec, "ems")
            self.registry.async_update_entity_platform.assert_called_once_with(
                spec.entity_id, "ems", new_config_entry_id="ems",
            )
        self.assertEqual(financial_transfer_plan(self.registry, {}, "ems"), ())
        for spec in FINANCIAL_INTEGRATORS:
            self.assertEqual(self.entries[spec.entity_id].unique_id, spec.unique_id)
            self.assertEqual(self.entries[spec.entity_id].platform, "ems")
        self.registry.async_remove.assert_not_called()
