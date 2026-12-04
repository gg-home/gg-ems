"""Home Assistant device metadata for EMS's logical service devices."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN
from .device_specs import DEVICE_NAMES


def device_info(device_key: str) -> DeviceInfo:
    """Return stable service-device metadata for an EMS responsibility."""
    return DeviceInfo(
        identifiers={(DOMAIN, device_key)},
        name=DEVICE_NAMES[device_key],
        entry_type=DeviceEntryType.SERVICE,
    )
