"""Native rolling statistics using Home Assistant's Recorder-backed sensor."""

from datetime import timedelta
import logging

from homeassistant.components.statistics.sensor import StatisticsSensor
from homeassistant.config import async_hass_config_yaml
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources

from .const import DOMAIN
from .statistics_migration import legacy_statistics_yaml_ids, statistics_transfer_plan
from .statistics_specs import STATISTICS_SENSORS, StatisticsSpec

_LOGGER = logging.getLogger(__name__)


def statistics_sensor(spec: StatisticsSpec) -> StatisticsSensor:
    """Reuse the core implementation and the original YAML defaults."""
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
    return sensor


async def async_prepare_statistics_handover(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[StatisticsSpec, ...]
) -> None:
    """Verify legacy YAML removal and ownership before transferring entries."""
    registry = er.async_get(hass)
    if transfers or any(registry.async_get(spec.entity_id) is None for spec in STATISTICS_SENSORS):
        try:
            config = await async_hass_config_yaml(hass)
        except (HomeAssistantError, OSError) as err:
            raise ConfigEntryNotReady("Cannot verify statistics YAML removal") from err
        if remaining := legacy_statistics_yaml_ids(config):
            raise ConfigEntryNotReady(
                "Remove only the six legacy statistics sensors: "
                + ", ".join(sorted(remaining))
            )

    try:
        current = statistics_transfer_plan(registry, entity_sources(hass), entry.entry_id)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    if current != transfers:
        raise ConfigEntryNotReady("Statistics registry changed during migration; retrying")
    if transfers and not hasattr(registry, "async_update_entity_platform"):
        raise ConfigEntryNotReady("Home Assistant does not support registry ownership transfer")


def transfer_statistics_entries(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[StatisticsSpec, ...]
) -> None:
    """Preserve registry UUIDs and entity IDs; core rebuilds samples from Recorder."""
    registry = er.async_get(hass)
    for spec in transfers:
        registry.async_update_entity_platform(
            spec.entity_id, DOMAIN, new_config_entry_id=entry.entry_id,
            new_unique_id=spec.unique_id,
        )
        _LOGGER.info("Transferred legacy statistics sensor: %s", spec.entity_id)
