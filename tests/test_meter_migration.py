"""Regression tests for the utility meter migration preflight."""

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

from ems.meter_specs import METERS, METER_ENTITIES, METER_SELECTORS, PV_TARIFFS
from ems.meter_migration import legacy_meter_yaml_keys, meter_transfer_plan, valid_meter_restore


class MeterMigrationTests(unittest.TestCase):
    def setUp(self):
        self.registry = Mock()
        self.entries = {
            spec.entity_id: SimpleNamespace(
                platform="utility_meter", unique_id=spec.legacy_unique_id,
                config_entry_id=None
            )
            for spec in METER_ENTITIES
        }
        self.registry.async_get.side_effect = self.entries.get
        self.registry.async_get_entity_id.side_effect = self.lookup

    def lookup(self, domain, platform, unique_id):
        return next((
            entity_id for entity_id, entry in self.entries.items()
            if entity_id.startswith(f"{domain}.")
            and entry.platform == platform and entry.unique_id == unique_id
        ), None)

    def test_exact_scope_and_tariffs(self):
        self.assertEqual(len(METERS), 4)
        self.assertEqual(len(METER_ENTITIES), 19)
        self.assertEqual(len(METER_SELECTORS), 3)
        self.assertEqual(sum(spec.domain == "sensor" for spec in METER_ENTITIES), 16)
        self.assertEqual(METER_ENTITIES[0].legacy_unique_id,
                         "pv_energy_production_daily_single_tariff")
        self.assertTrue(all(spec.unique_id.startswith("ems_") for spec in METER_ENTITIES))
        self.assertTrue(all(meter.tariffs == PV_TARIFFS for meter in METERS[1:]))
        self.assertTrue(all("pool" not in spec.entity_id for spec in METER_ENTITIES))

    def test_transfer_preserves_all_expected_entries(self):
        self.assertEqual(meter_transfer_plan(self.registry, {}, "ems"), METER_ENTITIES)
        self.registry.async_remove.assert_not_called()
        self.registry.async_update_entity_platform.assert_not_called()

    def test_active_unrenamed_missing_and_duplicate_entries_rejected(self):
        spec = METER_ENTITIES[0]
        with self.assertRaisesRegex(ValueError, "Remove the YAML"):
            meter_transfer_plan(self.registry, {spec.entity_id}, "ems")
        old_id = "sensor." + spec.object_id
        self.entries[old_id] = self.entries.pop(spec.entity_id)
        with self.assertRaisesRegex(ValueError, "Rename"):
            meter_transfer_plan(self.registry, {}, "ems")
        self.entries.pop(old_id)
        with self.assertRaisesRegex(ValueError, "Missing utility meter registry"):
            meter_transfer_plan(self.registry, {}, "ems")
        self.entries[spec.entity_id] = SimpleNamespace(
            platform="utility_meter", unique_id=spec.legacy_unique_id, config_entry_id=None
        )
        self.entries[spec.entity_id + "_2"] = SimpleNamespace(
            platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
        )
        with self.assertRaisesRegex(ValueError, "Native EMS identity already exists"):
            meter_transfer_plan(self.registry, {}, "ems")

    def test_fresh_and_completed_installation(self):
        self.entries.clear()
        self.assertEqual(meter_transfer_plan(self.registry, {}, "ems"), ())
        for spec in METER_ENTITIES:
            self.entries[spec.entity_id] = SimpleNamespace(
                platform="ems", unique_id=spec.unique_id, config_entry_id="ems"
            )
        self.assertEqual(meter_transfer_plan(self.registry, {}, "ems"), ())

    def test_yaml_only_blocks_ems_groups(self):
        self.assertEqual(legacy_meter_yaml_keys({"utility_meter": {
            "yard0_pool_heatpump_energy_daily": {},
            "daily_energy_evn": {},
            "ems_load_energy_daily": {"unique_id": "load_energy_daily"},
            "renamed": {"unique_id": "essential_load_energy_daily"},
        }}), {"ems_load_energy_daily", "renamed"})

    def test_restore_validation(self):
        data = SimpleNamespace(native_unit_of_measurement="kWh", native_value="0",
                               last_period="5.2", last_reset=object(),
                               last_valid_state=None, status="paused")
        self.assertTrue(valid_meter_restore(data))
        data.native_value = "NaN"
        self.assertFalse(valid_meter_restore(data))
        data.native_value = "12"
        data.last_valid_state = "Infinity"
        self.assertFalse(valid_meter_restore(data))
        data.last_valid_state = "100"
        data.last_reset = None
        self.assertFalse(valid_meter_restore(data))


    def test_paused_zero_tariff_without_unit_can_be_restored(self):
        # Actual legacy pv_offpeek payload: no source has been collected.
        data = SimpleNamespace(
            native_unit_of_measurement=None, native_value=0,
            last_period="0", last_reset=object(),
            last_valid_state=None, status="paused",
        )
        self.assertTrue(valid_meter_restore(data))

    def test_unitless_restore_is_not_a_general_bypass(self):
        fields = dict(
            native_unit_of_measurement=None, native_value=0,
            last_period="0", last_reset=object(),
            last_valid_state=None, status="paused",
        )
        for field, value in (
            ("native_value", 1),
            ("last_period", "1"),
            ("last_valid_state", "0"),
            ("status", "collecting"),
            ("native_unit_of_measurement", "Wh"),
            ("native_value", "NaN"),
            ("last_reset", None),
        ):
            with self.subTest(field=field, value=value):
                self.assertFalse(valid_meter_restore(
                    SimpleNamespace(**(fields | {field: value}))
                ))
