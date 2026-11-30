"""Publish significant EMS outcomes independently of control execution."""

from collections.abc import Callable, Hashable
import logging

_LOGGER = logging.getLogger(__name__)


class EmsActivity:
    """Send activity messages and suppress repeated identical decisions."""

    def __init__(self, emit: Callable[[str], None]) -> None:
        self._emit = emit
        self._last_values: dict[str, Hashable] = {}

    def publish(
        self, message: str, *, key: str | None = None, value: Hashable = None
    ) -> None:
        """Publish an outcome; optional keys deduplicate successive decisions."""
        if key is not None and key in self._last_values and self._last_values[key] == value:
            _LOGGER.debug("Suppressing repeated activity for %s: %s", key, value)
            return
        try:
            self._emit(message)
        except Exception:
            # Observability must never interrupt equipment control.
            _LOGGER.exception("Unable to publish EMS activity: %s", message)
            return
        if key is not None:
            self._last_values[key] = value
