"""EMS utility meters using Home Assistant's native meter and tariff classes."""

from datetime import timedelta
import math

from homeassistant.components.utility_meter.const import DATA_TARIFF_SENSORS, DATA_UTILITY
from homeassistant.components.utility_meter.select import TariffSelect
from homeassistant.components.utility_meter.sensor import UtilityMeterSensor
from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.event import async_track_time_change
from homeassistant.util import dt as dt_util
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.service import async_register_platform_entity_service

from .const import DOMAIN
from .devices import device_info
from .meter_specs import GRID_METER, METERS, TARIFF_NAMES, configured_meters, configured_meter_entities
from .tariffs import TariffPlan, legacy_plan
from .naming import PV_TARIFF_RENAMES
from .entity_config import resolve_entity_id


def register_meter_groups(
    hass: HomeAssistant, entity_ids: dict[str, str] | None = None,
    grid_meter_settings: dict[str, bool] | None = None,
    plan: TariffPlan | None = None,
) -> None:
    """Register only EMS groups in the core utility meter data structure."""
    entity_ids = entity_ids or {}
    groups = hass.data[DATA_UTILITY]
    meters = configured_meters(plan or legacy_plan({}))
    if occupied := [meter.native_key for meter in meters if meter.native_key in groups]:
        raise ConfigEntryNotReady("Utility meter group already loaded: " + ", ".join(occupied))
    for meter in meters:
        groups[meter.native_key] = {
            "source": resolve_entity_id(meter.source, entity_ids),
            DATA_TARIFF_SENSORS: [],
            "tariff_entity": meter.selector_id,
            **((grid_meter_settings or {}) if meter.key == GRID_METER.key else {}),
        }


def unregister_meter_groups(hass: HomeAssistant) -> None:
    """Release our parent meter groups after entities have been unloaded."""
    groups = hass.data[DATA_UTILITY]
    for meter in METERS:
        groups.pop(meter.native_key, None)


class GridUtilityMeterSensor(UtilityMeterSensor):
    """Ignore schedule metadata-only updates so core never subscribes twice."""

    @callback
    def async_tariff_change(self, event) -> None:
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if old is not None and new is not None and old.state == new.state:
            return
        super().async_tariff_change(event)


def meter_sensors(
    hass: HomeAssistant, entity_ids: dict[str, str] | None = None,
    plan: TariffPlan | None = None,
) -> list[UtilityMeterSensor]:
    """Build the existing daily meter behavior with native EMS entity IDs."""
    entity_ids = entity_ids or {}
    sensors = []
    plan = plan or legacy_plan({})
    for spec in configured_meter_entities(plan):
        if spec.domain != "sensor":
            continue
        meter = spec.meter
        if meter.key == GRID_METER.key:
            name = f"{meter.name} {plan.by_id(spec.tariff).name}"
        else:
            name = f"{meter.name} {TARIFF_NAMES[spec.tariff]}" if spec.tariff else meter.name
        group = hass.data[DATA_UTILITY][meter.native_key]
        sensor_class = GridUtilityMeterSensor if meter.key == GRID_METER.key else UtilityMeterSensor
        sensor = sensor_class(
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


class GridTariffSelect(EmsTariffSelect):
    """The schedule is authoritative; retired tariff meters remain paused."""

    def __init__(self, plan: TariffPlan, **kwargs) -> None:
        super().__init__(**kwargs)
        self._plan = plan

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._sync_schedule(dt_util.now())
        self.async_on_remove(
            async_track_time_change(self.hass, self._tick, minute=range(60), second=0)
        )

    @callback
    def _sync_schedule(self, now) -> bool:
        current = self._plan.at(now)
        next_change = self._plan.next_change(now)
        attributes = {
            "tariff_name": current.name,
            "next_tariff": next_change[0].name if next_change else None,
            "next_tariff_time": next_change[1].isoformat() if next_change else None,
        }
        changed = (self._current_tariff != current.id
                   or getattr(self, "_attr_extra_state_attributes", None) != attributes)
        self._current_tariff = current.id
        self._attr_extra_state_attributes = attributes
        return changed

    @callback
    def _tick(self, now) -> None:
        if self._sync_schedule(dt_util.as_local(now)):
            self.async_write_ha_state()

    async def async_select_option(self, option: str) -> None:
        """Prevent manual selections from contradicting the configured schedule."""
        if option != self._plan.at(dt_util.now()).id:
            raise ServiceValidationError("EMS grid tariff is controlled by its configured schedule")
        self._tick(dt_util.now())


def tariff_selectors(plan: TariffPlan | None = None) -> list[TariffSelect]:
    """Create native tariff selectors for their respective meter groups."""
    selectors = []
    plan = plan or legacy_plan({})
    for spec in configured_meter_entities(plan):
        if spec.domain != "select":
            continue
        kwargs = {"name": spec.meter.name, "yaml_slug": spec.unique_id,
                  "unique_id": spec.unique_id}
        if spec.meter.key == GRID_METER.key:
            selector = GridTariffSelect(plan, tariffs=[t.id for t in plan.active], **kwargs)
        else:
            selector = EmsTariffSelect(tariffs=list(spec.meter.tariffs), **kwargs)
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
