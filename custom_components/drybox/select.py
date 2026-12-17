"""Select platform for Drybox: fan and dehumidifier mode control."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import MODE_TO_VALUE, DryboxApiError
from .coordinator import DryboxConfigEntry
from .entity import DryboxEntity

# Writes go to a small embedded web server; send them one at a time.
PARALLEL_UPDATES = 1

OPTIONS = list(MODE_TO_VALUE)


@dataclass(frozen=True, kw_only=True)
class DryboxSelectDescription(SelectEntityDescription):
    """Describes a Drybox mode select."""

    group: str  # /cs group letter written to
    mode_key: str  # snapshot field holding the current mode


SELECTS: tuple[DryboxSelectDescription, ...] = (
    DryboxSelectDescription(
        key="dehumidifier_mode",
        translation_key="dehumidifier_mode",
        options=OPTIONS,
        group="H",
        mode_key="dehum_mode",
    ),
    DryboxSelectDescription(
        key="fan_mode",
        translation_key="fan_mode",
        options=OPTIONS,
        group="F",
        mode_key="fan_mode",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DryboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Drybox mode selects."""
    coordinator = entry.runtime_data
    async_add_entities(
        DryboxModeSelect(coordinator, description) for description in SELECTS
    )


class DryboxModeSelect(DryboxEntity, SelectEntity):
    """Auto/Off/On selector mapped to /cs?g=<group>&v=0|1|2."""

    entity_description: DryboxSelectDescription

    @property
    def current_option(self) -> str | None:
        """Return the mode the device reports."""
        mode = self.coordinator.data.get(self.entity_description.mode_key)
        return mode if mode in OPTIONS else None

    async def async_select_option(self, option: str) -> None:
        """Write the selected mode to the device."""
        try:
            await self.coordinator.client.async_set_mode(
                self.entity_description.group, option
            )
        except DryboxApiError as err:
            raise HomeAssistantError(
                f"Failed to set {self.entity_description.key} to {option}: {err}"
            ) from err
        await self.coordinator.async_request_refresh()
