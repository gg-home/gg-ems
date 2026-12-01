"""One-time ownership handover for previous-period load sensors."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import YESTERDAY_SENSORS, YesterdayEnergySpec
from .template_handover import async_prepare_template_handover, transfer_template_entries


async def async_prepare_yesterday_handover(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[YesterdayEnergySpec, ...]
) -> None:
    """Verify legacy YAML removal and registry ownership before transfer."""
    await async_prepare_template_handover(hass, entry, transfers, YESTERDAY_SENSORS, "yesterday")


def transfer_yesterday_entries(
    hass: HomeAssistant, entry: ConfigEntry, transfers: tuple[YesterdayEnergySpec, ...]
) -> None:
    """Preserve each entity ID and registry UUID."""
    transfer_template_entries(hass, entry, transfers, "yesterday")
