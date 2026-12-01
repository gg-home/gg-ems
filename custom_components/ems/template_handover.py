"""Shared in-place handover for derived EMS template sensors."""

import logging

from homeassistant.config import async_hass_config_yaml
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import entity_sources

from .const import DOMAIN
from .migration import TemplateSpec, legacy_template_yaml_ids, template_transfer_plan

_LOGGER = logging.getLogger(__name__)


async def async_prepare_template_handover(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[TemplateSpec, ...],
    specs: tuple[TemplateSpec, ...], group: str,
) -> None:
    """Verify legacy YAML removal and registry ownership before transfer."""
    registry = er.async_get(hass)
    if transfers or any(registry.async_get(spec.entity_id) is None for spec in specs):
        try:
            config = await async_hass_config_yaml(hass)
        except (HomeAssistantError, OSError) as err:
            raise ConfigEntryNotReady(f"Cannot verify {group} sensor YAML removal") from err
        if remaining := legacy_template_yaml_ids(config, specs):
            raise ConfigEntryNotReady(
                f"Remove only the legacy {group} templates: "
                + ", ".join(sorted(remaining))
            )

    try:
        current = template_transfer_plan(registry, entity_sources(hass), entry.entry_id, specs, group)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    if current != transfers:
        raise ConfigEntryNotReady(f"{group} sensor registry changed during migration; retrying")
    if transfers and not hasattr(registry, "async_update_entity_platform"):
        raise ConfigEntryNotReady("Home Assistant does not support registry ownership transfer")


def transfer_template_entries(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[TemplateSpec, ...],
    group: str,
) -> None:
    """Preserve each entity ID and registry UUID; calculations need no counter seed."""
    registry = er.async_get(hass)
    for spec in transfers:
        registry.async_update_entity_platform(
            spec.entity_id, DOMAIN, new_config_entry_id=entry.entry_id,
            new_unique_id=spec.unique_id,
        )
        _LOGGER.info("Transferred legacy %s sensor: %s", group, spec.entity_id)
