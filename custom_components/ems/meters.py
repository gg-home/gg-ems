"""EMS utility meters using Home Assistant's native meter and tariff classes."""

from datetime import timedelta
import logging
import math

from homeassistant.components.utility_meter.const import DATA_TARIFF_SENSORS, DATA_UTILITY
from homeassistant.components.utility_meter.select import TariffSelect
from homeassistant.components.utility_meter.sensor import (
    UtilityMeterSensor,
    UtilitySensorExtraStoredData,
)
from homeassistant.config import async_hass_config_yaml
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er, restore_state
from homeassistant.helpers.entity import entity_sources
from homeassistant.helpers.service import async_register_platform_entity_service

from .const import DOMAIN
from .meter_migration import legacy_meter_yaml_keys, meter_transfer_plan, valid_meter_restore
from .meter_specs import METERS, METER_ENTITIES, MeterEntitySpec

_LOGGER = logging.getLogger(__name__)


def _restorable(hass: HomeAssistant, spec: MeterEntitySpec) -> bool:
    data = restore_state.async_get(hass)
    getter = getattr(data, "async_get_stored_state", None)
    stored = getter(spec.entity_id) if getter else data.last_states.get(spec.entity_id)
    if stored is None:
        return False
    if spec.domain == "select":
        return stored.state.state in spec.meter.tariffs
    if stored.extra_data is None:
        return False
    try:
        restored = UtilitySensorExtraStoredData.from_dict(stored.extra_data.as_dict())
        return valid_meter_restore(restored)
    except (ArithmeticError, AttributeError, KeyError, TypeError, ValueError):
        return False


async def async_prepare_meter_handover(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[MeterEntitySpec, ...]
) -> None:
    """Validate YAML, group ownership and all legacy restore payloads."""
    registry = er.async_get(hass)
    if transfers or any(
        registry.async_get(spec.entity_id) is None for spec in METER_ENTITIES
    ):
        try:
            config = await async_hass_config_yaml(hass)
        except (HomeAssistantError, OSError) as err:
            raise ConfigEntryNotReady("Cannot verify utility meter YAML was removed") from err
        if remaining := legacy_meter_yaml_keys(config):
            raise ConfigEntryNotReady(
                "Remove only the four EMS utility meter YAML groups: "
                + ", ".join(sorted(remaining))
            )

    try:
        current = meter_transfer_plan(registry, entity_sources(hass), entry.entry_id)
    except ValueError as err:
        raise ConfigEntryNotReady(str(err)) from err
    if current != transfers:
        raise ConfigEntryNotReady("Utility meter registry changed during migration; retrying")

    if transfers and not hasattr(registry, "async_update_entity_platform"):
        raise ConfigEntryNotReady("Home Assistant does not support registry ownership transfer")
    missing = [spec.entity_id for spec in transfers if not _restorable(hass, spec)]
    if missing:
        raise ConfigEntryNotReady(
            "Utility meter restore data missing or invalid; do not delete registry entries: "
            + ", ".join(missing)
        )
    groups = hass.data[DATA_UTILITY]
    if occupied := [meter.native_key for meter in METERS if meter.native_key in groups]:
        raise ConfigEntryNotReady("Utility meter group already loaded: " + ", ".join(occupied))


def transfer_meter_entries(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[MeterEntitySpec, ...]
) -> None:
    """Move existing registry entries without changing their entity IDs or UUIDs."""
    registry = er.async_get(hass)
    for spec in transfers:
        registry.async_update_entity_platform(
            spec.entity_id, DOMAIN, new_config_entry_id=entry.entry_id,
            new_unique_id=spec.unique_id,
        )
        _LOGGER.info("Transferred legacy utility meter entity: %s", spec.entity_id)


def register_meter_groups(hass: HomeAssistant) -> None:
    """Register only EMS groups in the core utility meter data structure."""
    groups = hass.data[DATA_UTILITY]
    for meter in METERS:
        groups[meter.native_key] = {
            "source": meter.source,
            DATA_TARIFF_SENSORS: [],
            "tariff_entity": meter.selector_id,
        }


def unregister_meter_groups(hass: HomeAssistant) -> None:
    """Release our parent meter groups after entities have been unloaded."""
    groups = hass.data[DATA_UTILITY]
    for meter in METERS:
        groups.pop(meter.native_key, None)


def meter_sensors(hass: HomeAssistant) -> list[UtilityMeterSensor]:
    """Build the existing daily meter behavior with native EMS entity IDs."""
    sensors = []
    for spec in METER_ENTITIES:
        if spec.domain != "sensor":
            continue
        meter = spec.meter
        name = f"{meter.name} {spec.tariff}" if spec.tariff else meter.name
        sensor = UtilityMeterSensor(
            cron_pattern=None, delta_values=False, meter_offset=timedelta(0),
            meter_type="daily", name=name, net_consumption=False,
            parent_meter=meter.native_key, periodically_resetting=True,
            source_entity=meter.source, tariff_entity=meter.selector_id,
            tariff=spec.tariff, unique_id=spec.unique_id,
            sensor_always_available=False, suggested_entity_id=spec.entity_id,
        )
        sensor._attr_translation_key = None
        hass.data[DATA_UTILITY][meter.native_key][DATA_TARIFF_SENSORS].append(sensor)
        sensors.append(sensor)
    return sensors


def tariff_selectors() -> list[TariffSelect]:
    """Create the three tariff selectors with the unchanged option set."""
    selectors = []
    for spec in METER_ENTITIES:
        if spec.domain != "select":
            continue
        selector = TariffSelect(
            name=spec.meter.name, tariffs=list(spec.meter.tariffs),
            yaml_slug=spec.unique_id, unique_id=spec.unique_id,
        )
        selector._attr_translation_key = None
        selectors.append(selector)
    return selectors


async def _calibrate(entity, call: ServiceCall) -> None:
    """Expose the core calibration method on EMS-owned utility meters only."""
    if not isinstance(entity, UtilityMeterSensor):
        raise ServiceValidationError("Target must be an EMS utility meter sensor")
    try:
        value = float(call.data["value"])
    except (KeyError, OverflowError, TypeError, ValueError) as err:
        raise ServiceValidationError("A finite calibration value is required") from err
    if not math.isfinite(value):
        raise ServiceValidationError("A finite calibration value is required")
    await entity.async_calibrate(call.data["value"])


def register_meter_calibration(hass: HomeAssistant) -> None:
    """Keep calibration available without overriding the external core action."""
    async_register_platform_entity_service(
        hass, DOMAIN, "calibrate", entity_domain="sensor",
        func=_calibrate, schema={"value": cv.string},
    )
