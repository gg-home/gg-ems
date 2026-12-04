"""Native rolling statistics using Home Assistant's Recorder-backed sensor."""

from datetime import timedelta

from homeassistant.components.statistics.sensor import StatisticsSensor
from homeassistant.helpers.entity import EntityCategory

from .devices import device_info
from .statistics_specs import StatisticsSpec


def statistics_sensor(spec: StatisticsSpec) -> StatisticsSensor:
    """Create a core Statistics sensor with EMS sampling settings."""
    sensor = StatisticsSensor(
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

