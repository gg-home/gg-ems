"""Read Home Assistant entity states using the legacy numeric fallbacks."""

from homeassistant.core import HomeAssistant


class Readings:
    """Adapter for the existing Home Assistant entity IDs."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def number(self, entity_id: str, default: float = 0) -> float:
        """Read a numeric state, falling back as the templates did."""
        state = self.hass.states.get(entity_id)
        return self._float(state.state if state else None, default)

    def attribute(self, entity_id: str, key: str, default: float = 0) -> float:
        """Read a numeric attribute."""
        state = self.hass.states.get(entity_id)
        return self._float(state.attributes.get(key) if state else None, default)

    def is_state(self, entity_id: str, state: str) -> bool:
        """Test an exact Home Assistant state."""
        return self.hass.states.is_state(entity_id, state)

    @staticmethod
    def _float(value: object, default: float) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
