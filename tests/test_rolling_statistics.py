"""Regression tests for the statistics startup recovery adapter."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

if "ems" not in sys.modules:
    package = ModuleType("ems")
    package.__path__ = [
        str(Path(__file__).resolve().parents[1] / "custom_components" / "ems")
    ]
    sys.modules["ems"] = package

from ems.statistics_specs import STATISTICS_SENSORS


class CoreStatisticsStub:
    """Model the core startup contract without a running Home Assistant."""

    def __init__(self, **kwargs):
        self._source_entity_id = kwargs["source_entity_id"]
        self.settings = kwargs
        self.available = False
        self.native_value = None
        self.hass = SimpleNamespace(states=Mock())
        self.startup_finished = False
        self._async_handle_new_state = Mock()

    async def async_added_to_hass(self):
        self.startup_finished = True


def load_adapter():
    """Import the production adapter against isolated core test doubles."""
    statistics = ModuleType("homeassistant.components.statistics.sensor")
    statistics.StatisticsSensor = CoreStatisticsStub
    entity = ModuleType("homeassistant.helpers.entity")
    entity.EntityCategory = SimpleNamespace(DIAGNOSTIC="diagnostic")
    devices = ModuleType("ems.devices")
    devices.device_info = Mock(return_value={})
    path = Path(__file__).resolve().parents[1] / "custom_components" / "ems" / "rolling_statistics.py"
    spec = importlib.util.spec_from_file_location("ems._rolling_statistics_test", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        statistics.__name__: statistics,
        entity.__name__: entity,
        devices.__name__: devices,
    }):
        spec.loader.exec_module(module)
    return module


class StatisticsStartupTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.adapter = load_adapter()
        self.sensor = self.adapter.statistics_sensor(STATISTICS_SENSORS[0])

    async def test_recovers_after_core_startup(self):
        source = SimpleNamespace(state="3.9", last_reported_timestamp=1234.5)
        self.sensor.hass.states.get.return_value = source

        def receive(state, timestamp):
            self.assertTrue(self.sensor.startup_finished)
            self.assertIs(state, source)
            self.assertEqual(timestamp, 1234.5)

        self.sensor._async_handle_new_state.side_effect = receive
        await self.sensor.async_added_to_hass()
        self.sensor.hass.states.get.assert_called_once_with(STATISTICS_SENSORS[0].source)
        self.sensor._async_handle_new_state.assert_called_once_with(source, 1234.5)

    async def test_healthy_statistics_not_resampled(self):
        self.sensor.available = True
        self.sensor.native_value = 0.0
        await self.sensor.async_added_to_hass()
        self.sensor.hass.states.get.assert_not_called()
        self.sensor._async_handle_new_state.assert_not_called()

    async def test_invalid_or_missing_source_not_sampled(self):
        for state in (None, "unavailable", "unknown", "nan", "inf", "invalid"):
            with self.subTest(state=state):
                self.sensor.hass.states.get.return_value = (
                    None if state is None else SimpleNamespace(state=state)
                )
                await self.sensor.async_added_to_hass()
                self.sensor._async_handle_new_state.assert_not_called()

    async def test_available_but_empty_buffer_recovers(self):
        self.sensor.available = True
        source = SimpleNamespace(state="0", last_reported_timestamp=100)
        self.sensor.hass.states.get.return_value = source
        await self.sensor.async_added_to_hass()
        self.sensor._async_handle_new_state.assert_called_once_with(source, 100)
