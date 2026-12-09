"""Read Home Assistant entity states through configured EMS mappings."""

from homeassistant.core import HomeAssistant

from .entity_config import resolve_entity_id


class Readings:
    """Adapter for reading configured Home Assistant entities."""

    def __init__(
        self, hass: HomeAssistant, entity_ids: dict[str, str] | None = None,
        numbers: dict[str, float] | None = None,
    ) -> None:
        self.hass = hass
        self.entity_ids = entity_ids or {}
        self._numbers = numbers or {}

    @property
    def peak_price_entity(self) -> str:
        """Return the selected peak price source, with the legacy default."""
        return self.entity_ids.get(
            "ems_config:peak_price", "input_number.energy_price_peak"
        )

    @property
    def offpeak_price_entity(self) -> str:
        """Return the selected off-peak price source, with the legacy default."""
        return self.entity_ids.get(
            "ems_config:offpeak_price", "input_number.energy_price_offpeak"
        )

    def number(self, entity_id: str, default: float = 0) -> float:
        """Read a configured number or numeric state with the supplied fallback."""
        if entity_id in self._numbers:
            return self._numbers[entity_id]
        state = self.hass.states.get(resolve_entity_id(entity_id, self.entity_ids))
        return self._float(state.state if state else None, default)

    def number_required(self, entity_id: str) -> float:
        """Read a required numeric input or report it unavailable."""
        if entity_id in self._numbers:
            return self._numbers[entity_id]
        state = self.hass.states.get(resolve_entity_id(entity_id, self.entity_ids))
        try:
            return float(state.state if state else None)
        except (TypeError, ValueError) as err:
            raise ValueError(f"Numeric input unavailable: {entity_id}") from err

    def attribute(
        self, entity_id: str, key: str, default: float = 0
    ) -> float:
        """Read a numeric attribute."""
        state = self.hass.states.get(resolve_entity_id(entity_id, self.entity_ids))
        return self._float(state.attributes.get(key) if state else None, default)

    def is_state(self, entity_id: str, state: str) -> bool:
        """Test an exact Home Assistant state."""
        return self.hass.states.is_state(
            resolve_entity_id(entity_id, self.entity_ids), state
        )

    @staticmethod
    def _float(value: object, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
