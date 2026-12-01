"""One-time ownership handover for previous-period load sensors."""

import logging

from homeassistant.config import async_hass_config_yaml
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources

from .const import DOMAIN, YESTERDAY_SENSORS, YesterdayEnergySpec
from .migration import legacy_yesterday_yaml_ids, yesterday_transfer_plan

_LOGGER = logging.getLogger(__name__)


async def async_prepare_yesterday_handover(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[YesterdayEnergySpec, ...]
) -> None:
    """Verify legacy YAML removal and registry ownership before transfer."""
    registry = er.async_get(hass)
    if transfers or any(registry.async_get(spec.entity_id) is None for spec in YESTERDAY_SENSORS):
        try:
            config = await async_hass_config_yaml(hass)
        except (HomeAssistantError, OSError) as err:
            raise ConfigEntryNotReady("Cannot verify yesterday sensor YAML removal") from err
        if remaining := legacy_yesterday_yaml_ids(config):
            raise ConfigEntryNotReady(
                "Remove only the five legacy yesterday templates: "
                + ", ".join(sorted(remaining))
            )

    try:
        current = yesterday_transfer_plan(registry, entity_sources(hass), entry.entry_id)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    if current != transfers:
        raise ConfigEntryNotReady("Yesterday sensor registry changed during migration; retrying")
    if transfers and not hasattr(registry, "async_update_entity_platform"):
        raise ConfigEntryNotReady("Home Assistant does not support registry ownership transfer")


def transfer_yesterday_entries(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[YesterdayEnergySpec, ...]
) -> None:
    """Preserve each entity ID and registry UUID; calculations need no counter seed."""
    registry = er.async_get(hass)
    for spec in transfers:
        registry.async_update_entity_platform(
            spec.entity_id, DOMAIN, new_config_entry_id=entry.entry_id,
            new_unique_id=spec.unique_id,
        )
        _LOGGER.info("Transferred legacy yesterday sensor: %s", spec.entity_id)
