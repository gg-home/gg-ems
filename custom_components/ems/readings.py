"""Read Home Assistant entity states with numeric fallbacks."""

from homeassistant.core import HomeAssistant


class Readings:
    """Adapter for the existing Home Assistant entity IDs."""

    def __init__(
        self,
        hass: HomeAssistant,
        peak_price_entity: str | None = None,
        offpeak_price_entity: str | None = None,
    ) -> None:
        self.hass = hass
        self.peak_price_entity = peak_price_entity
        self.offpeak_price_entity = offpeak_price_entity

    def number(self, entity_id: str, default: float = 0) -> float:
        """Read a numeric state with the supplied fallback."""
        state = self.hass.states.get(entity_id)
        return self._float(state.state if state else None, default)

    def attribute(self, entity_id: str, key: str, default: float = 0) -> float:
        """Read a numeric attribute."""
        state = self.hass.states.get(entity_id)
        return self._float(state.attributes.get(key) if state else None, default)

    def number_required(self, entity_id: str | None) -> float:
        """Read a required numeric input or report it unavailable."""
        if entity_id is None:
            raise ValueError("Numeric input entity is not configured")
        state = self.hass.states.get(entity_id)
        try:
            return float(state.state if state else None)
        except (TypeError, ValueError) as err:
            raise ValueError(f"Numeric input unavailable: {entity_id}") from err

    def is_state(self, entity_id: str, state: str) -> bool:
        """Test an exact Home Assistant state."""
        return self.hass.states.is_state(entity_id, state)

    @staticmethod
    def _float(value: object, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
