"""Regression tests for the EMS activity publisher."""

from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, call

if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")
    ]
    sys.modules["ems"] = package

from ems.activity import EmsActivity


class EmsActivityTests(unittest.TestCase):
    def setUp(self):
        self.emit = Mock()
        self.activity = EmsActivity(self.emit)

    def test_only_changed_decisions_are_published(self):
        self.activity.publish("Peak", key="tariff", value="peak")
        self.activity.publish("Still peak", key="tariff", value="peak")
        self.activity.publish("Offpeak", key="tariff", value="offpeak")
        self.activity.publish("Peak again", key="tariff", value="peak")
        self.assertEqual(
            self.emit.call_args_list, [call("Peak"), call("Offpeak"), call("Peak again")]
        )

    def test_independent_keys_and_unkeyed_events(self):
        self.activity.publish("Grid enabled", key="permission", value=True)
        self.activity.publish("Mode enabled", key="mode", value=True)
        self.activity.publish("Forecast update")
        self.activity.publish("Forecast update")
        self.assertEqual(self.emit.call_count, 4)

    def test_publish_failure_does_not_interrupt_control_or_cache_value(self):
        self.emit.side_effect = RuntimeError("Activity unavailable")
        with self.assertLogs("ems.activity", level="ERROR"):
            self.activity.publish("Peak", key="tariff", value="peak")
        self.emit.side_effect = None
        self.activity.publish("Peak", key="tariff", value="peak")
        self.activity.publish("Peak", key="tariff", value="peak")
        self.assertEqual(self.emit.call_count, 2)
