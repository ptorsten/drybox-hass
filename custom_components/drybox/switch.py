"""Switch platform for Drybox: on/off device settings."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DryboxConfigEntry
from .entity import DryboxEntity

# Writes go to a small embedded web server; send them one at a time.
PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class DryboxSwitchDescription(SwitchEntityDescription):
    """Describes an on/off Drybox setting."""

    setting: str  # /gs and /cs field name, e.g. "s1"


SWITCHES: tuple[DryboxSwitchDescription, ...] = (
    DryboxSwitchDescription(
        key="energy_save",
        translation_key="energy_save",
        setting="s1",
        entity_category=EntityCategory.CONFIG,
    ),
    DryboxSwitchDescription(
        key="mould_index",
        translation_key="mould_index",
        setting="s3",
        entity_category=EntityCategory.CONFIG,
    ),
    DryboxSwitchDescription(
        key="night_mode",
        translation_key="night_mode",
        setting="s6",
        entity_category=EntityCategory.CONFIG,
    ),
    DryboxSwitchDescription(
        key="radon_mode",
        translation_key="radon_mode",
        setting="s7",
        entity_category=EntityCategory.CONFIG,
    ),
    DryboxSwitchDescription(
        key="fan_low_temp_cutoff",
        translation_key="fan_low_temp_cutoff",
        setting="s8",
        entity_category=EntityCategory.CONFIG,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DryboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Drybox on/off settings."""
    coordinator = entry.runtime_data
    async_add_entities(
        DryboxSwitch(coordinator, description)
        for description in SWITCHES
        if coordinator.data.setting(description.setting) is not None
    )


class DryboxSwitch(DryboxEntity, SwitchEntity):
    """An on/off setting written with /cs?<setting>=0|1."""

    entity_description: DryboxSwitchDescription

    @property
    def is_on(self) -> bool | None:
        """Return true if the setting is enabled."""
        value = self.coordinator.data.setting(self.entity_description.setting)
        return None if value is None else value == 1

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable the setting."""
        await self.coordinator.async_write_setting(self.entity_description.setting, 1)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable the setting."""
        await self.coordinator.async_write_setting(self.entity_description.setting, 0)
