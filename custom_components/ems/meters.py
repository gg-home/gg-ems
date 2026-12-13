"""EMS utility meters using Home Assistant's native meter and tariff classes."""

from datetime import timedelta
import math

from homeassistant.components.utility_meter.const import DATA_TARIFF_SENSORS, DATA_UTILITY
from homeassistant.components.utility_meter.select import TariffSelect
from homeassistant.components.utility_meter.sensor import UtilityMeterSensor
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service

from .const import DOMAIN
from .devices import device_info
from .meter_specs import GRID_METER, METERS, METER_ENTITIES, TARIFF_NAMES
from .naming import PV_TARIFF_RENAMES
from .entity_config import resolve_entity_id


def register_meter_groups(
    hass: HomeAssistant, entity_ids: dict[str, str] | None = None,
    grid_meter_settings: dict[str, bool] | None = None,
) -> None:
    """Register only EMS groups in the core utility meter data structure."""
    entity_ids = entity_ids or {}
    groups = hass.data[DATA_UTILITY]
    if occupied := [meter.native_key for meter in METERS if meter.native_key in groups]:
        raise ConfigEntryNotReady("Utility meter group already loaded: " + ", ".join(occupied))
    for meter in METERS:
        groups[meter.native_key] = {
            "source": resolve_entity_id(meter.source, entity_ids),
            DATA_TARIFF_SENSORS: [],
            "tariff_entity": meter.selector_id,
            **((grid_meter_settings or {}) if meter == GRID_METER else {}),
        }


def unregister_meter_groups(hass: HomeAssistant) -> None:
    """Release our parent meter groups after entities have been unloaded."""
    groups = hass.data[DATA_UTILITY]
    for meter in METERS:
        groups.pop(meter.native_key, None)


def meter_sensors(
    hass: HomeAssistant, entity_ids: dict[str, str] | None = None
) -> list[UtilityMeterSensor]:
    """Build the existing daily meter behavior with native EMS entity IDs."""
    entity_ids = entity_ids or {}
    sensors = []
    for spec in METER_ENTITIES:
        if spec.domain != "sensor":
            continue
        meter = spec.meter
        name = f"{meter.name} {TARIFF_NAMES[spec.tariff]}" if spec.tariff else meter.name
        group = hass.data[DATA_UTILITY][meter.native_key]
        sensor = UtilityMeterSensor(
            cron_pattern=None, delta_values=False, meter_offset=timedelta(0),
            meter_type="daily", name=name, net_consumption=False,
            parent_meter=meter.native_key,
            periodically_resetting=group.get("periodically_resetting", True),
            source_entity=resolve_entity_id(meter.source, entity_ids),
            tariff_entity=meter.selector_id,
            tariff=spec.tariff, unique_id=spec.unique_id,
            sensor_always_available=group.get("always_available", False),
            suggested_entity_id=spec.entity_id,
        )
        sensor._attr_translation_key = None
        sensor._attr_device_info = device_info(meter.device_key)
        hass.data[DATA_UTILITY][meter.native_key][DATA_TARIFF_SENSORS].append(sensor)
        sensors.append(sensor)
    return sensors


class EmsTariffSelect(TariffSelect):
    """Restore corrected tariff options without changing the saved selection."""

    _attr_entity_category = EntityCategory.CONFIG

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        previous = await self.async_get_last_state()
        if previous is not None:
            corrected = PV_TARIFF_RENAMES.get(previous.state, previous.state)
            if corrected in self.options:
                self._current_tariff = corrected


def tariff_selectors() -> list[TariffSelect]:
    """Create native tariff selectors for their respective meter groups."""
    selectors = []
    for spec in METER_ENTITIES:
        if spec.domain != "select":
            continue
        selector = EmsTariffSelect(
            name=spec.meter.name, tariffs=list(spec.meter.tariffs),
            yaml_slug=spec.unique_id, unique_id=spec.unique_id,
        )
        selector._attr_translation_key = None
        selector._attr_device_info = device_info(spec.meter.device_key)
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
