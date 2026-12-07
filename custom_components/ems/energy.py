"""Energy and monetary integration sensors."""

from datetime import timedelta

from homeassistant.components.integration.sensor import IntegrationSensor
from homeassistant.const import UnitOfTime

from .const import EnergyIntegratorSpec
from .devices import device_info
from .entity_config import resolve_entity_id


def energy_integrator(
    spec: EnergyIntegratorSpec, entity_ids: dict[str, str] | None = None
) -> IntegrationSensor:
    """Create a core integral sensor with the EMS operating parameters."""
    sensor = IntegrationSensor(
        integration_method=spec.method,
        name=spec.name,
        round_digits=spec.round_digits,
        source_entity=resolve_entity_id(spec.source, entity_ids or {}),
        unique_id=spec.unique_id,
        device_class=None,
        unit_prefix=spec.unit_prefix,
        unit_time=UnitOfTime.HOURS,
        max_sub_interval=(timedelta(minutes=spec.max_sub_interval_minutes)
                          if spec.max_sub_interval_minutes is not None else None),
    )
    sensor.entity_id = spec.entity_id
    sensor._attr_device_info = device_info(spec.device_key)
    return sensor

