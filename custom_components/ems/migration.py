"""Read-only checks for native EMS entity ID migration conflicts."""

from collections.abc import Iterable
from typing import TYPE_CHECKING

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.core import StateMachine
    from homeassistant.helpers.entity_registry import EntityRegistry


def entity_id_conflicts(
    entity_ids: Iterable[str],
    registry: "EntityRegistry",
    states: "StateMachine",
) -> str | None:
    """Report every occupied ID and renamed native entity in one setup error."""
    occupied = []
    renamed = []
    for entity_id in entity_ids:
        domain, object_id = entity_id.split(".", 1)
        registered_id = registry.async_get_entity_id(domain, DOMAIN, object_id)
        if registered_id is not None and registered_id != entity_id:
            renamed.append(f"{registered_id} -> {entity_id}")

        existing = registry.async_get(entity_id)
        if (existing is not None and existing.platform != DOMAIN) or (
            existing is None and states.get(entity_id) is not None
        ):
            occupied.append(entity_id)

    messages = []
    if occupied:
        messages.append(
            "Legacy entity IDs still occupied (remove only obsolete registry "
            "entries after replacing the legacy YAML): " + ", ".join(occupied)
        )
    if renamed:
        messages.append(
            "Restore native EMS entity IDs (rename, do not delete): "
            + ", ".join(renamed)
        )
    return "; ".join(messages) if messages else None
