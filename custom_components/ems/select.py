"""EMS utility meter tariff selectors and manual season mode."""

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import SEASON_MODE_ENTITY_ID, SEASON_MODES
from .devices import device_info
from .device_specs import CONTROLLER
from .meters import tariff_selectors
from .entity_config import entry_tariff_plan


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up EMS tariff selectors and manual season selection."""
    async_add_entities([*tariff_selectors(entry_tariff_plan(entry)), EmsSeasonMode()])


class EmsSeasonMode(SelectEntity, RestoreEntity):
    """User-selected season, independent of automatic tariff or charge control."""

    entity_id = SEASON_MODE_ENTITY_ID
    _attr_unique_id = "ems_season_mode"
    _attr_name = "EMS Season Mode"
    _attr_icon = "mdi:home-thermometer"
    _attr_options = list(SEASON_MODES)
    _attr_current_option = SEASON_MODES[0]
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.CONFIG
    _attr_device_info = device_info(CONTROLLER)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        state = await self.async_get_last_state()
        if state is not None and state.state in self.options:
            self._attr_current_option = state.state

    async def async_select_option(self, option: str) -> None:
        """Save the user's selection using the normal Home Assistant restore path."""
        if option not in self.options:
            raise ValueError(f"Invalid EMS season: {option}")
        self._attr_current_option = option
        self.async_write_ha_state()
