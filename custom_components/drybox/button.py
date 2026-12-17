"""Button platform for Drybox: one-shot device commands."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import DryboxApiError
from .coordinator import DryboxConfigEntry
from .entity import DryboxEntity

# Writes go to a small embedded web server; send them one at a time.
PARALLEL_UPDATES = 1

FILTER_RESET = ButtonEntityDescription(
    key="filter_reset",
    translation_key="filter_reset",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DryboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Drybox buttons."""
    async_add_entities([DryboxFilterResetButton(entry.runtime_data, FILTER_RESET)])


class DryboxFilterResetButton(DryboxEntity, ButtonEntity):
    """Tells the device the filter was changed (/cs?g=B&v=2)."""

    async def async_press(self) -> None:
        """Reset the filter counter."""
        try:
            await self.coordinator.client.async_reset_filter()
        except DryboxApiError as err:
            raise HomeAssistantError(f"Failed to reset the filter: {err}") from err
        await self.coordinator.async_request_refresh()
