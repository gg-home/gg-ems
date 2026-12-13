"""Native rolling statistics using Home Assistant's Recorder-backed sensor."""

from datetime import timedelta
import math

from homeassistant.components.statistics.sensor import StatisticsSensor
from homeassistant.helpers.entity import EntityCategory

from .devices import device_info
from .statistics_specs import StatisticsSpec


class EmsStatisticsSensor(StatisticsSensor):
    """Recover a source report missed during Recorder initialization."""

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()

        # Core loads Recorder history before attaching live source listeners.
        # A source may already have recovered while that query was in flight.
        # Leave healthy statistics alone to avoid adding an unnecessary sample.
        if self.available and self.native_value is not None:
            return

        source = self.hass.states.get(self._source_entity_id)
        if source is None:
            return
        try:
            if not math.isfinite(float(source.state)):
                return
        except (TypeError, ValueError):
            return

        # Use the original report timestamp, not a synthetic new measurement.
        # Core handles the existing buffer, expiry, calculation and state write.
        self._async_handle_new_state(source, source.last_reported_timestamp)


def statistics_sensor(spec: StatisticsSpec) -> StatisticsSensor:
    """Create a core Statistics sensor with EMS sampling settings."""
    sensor = EmsStatisticsSensor(
        source_entity_id=spec.source,
        name=spec.name,
        unique_id=spec.unique_id,
        state_characteristic=spec.characteristic,
        samples_max_buffer_size=None,
        samples_max_age=timedelta(days=spec.max_age_days),
        samples_keep_last=False,
        precision=2,
        percentile=50,
    )
    sensor.entity_id = spec.entity_id
    sensor._attr_device_info = device_info(spec.device_key)
    sensor._attr_entity_category = EntityCategory.DIAGNOSTIC
    return sensor
