"""Number platform for Drybox: numeric device settings such as the RH setpoint."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import DryboxConfigEntry
from .entity import DryboxEntity

# Writes go to a small embedded web server; send them one at a time.
PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class DryboxNumberDescription(NumberEntityDescription):
    """Describes a numeric Drybox setting."""

    setting: str  # /gs and /cs field name, e.g. "s5"


NUMBERS: tuple[DryboxNumberDescription, ...] = (
    DryboxNumberDescription(
        key="rh_setpoint",
        translation_key="rh_setpoint",
        setting="s5",
        device_class=NumberDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=0,
        native_max_value=100,
        native_step=1,
        mode=NumberMode.BOX,
    ),
    DryboxNumberDescription(
        key="rh_hysteresis",
        translation_key="rh_hysteresis",
        setting="s0",
        entity_category=EntityCategory.CONFIG,
        native_unit_of_measurement=PERCENTAGE,
        native_min_value=0,
        native_max_value=3,
        native_step=1,
        mode=NumberMode.BOX,
    ),
    DryboxNumberDescription(
        key="start_delay",
        translation_key="start_delay",
        setting="s4",
        entity_category=EntityCategory.CONFIG,
        device_class=NumberDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        native_min_value=0,
        native_max_value=48,
        native_step=12,
        mode=NumberMode.BOX,
    ),
    DryboxNumberDescription(
        key="volume",
        translation_key="volume",
        setting="s9",
        entity_category=EntityCategory.CONFIG,
        native_min_value=1,
        native_max_value=5,
        native_step=1,
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DryboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Drybox numeric settings."""
    coordinator = entry.runtime_data
    async_add_entities(
        DryboxNumber(coordinator, description)
        for description in NUMBERS
        if coordinator.data.setting(description.setting) is not None
    )


class DryboxNumber(DryboxEntity, NumberEntity):
    """A numeric setting written with /cs?<setting>=<value>."""

    entity_description: DryboxNumberDescription

    @property
    def native_value(self) -> float | None:
        """Return the value the device reports."""
        return self.coordinator.data.setting(self.entity_description.setting)

    async def async_set_native_value(self, value: float) -> None:
        """Write the new value to the device."""
        await self.coordinator.async_write_setting(
            self.entity_description.setting, int(value)
        )
