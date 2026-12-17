"""Binary sensor platform for Drybox."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .api import DryboxData
from .coordinator import DryboxConfigEntry
from .entity import DryboxEntity

# Coordinator-based platform: no per-entity polling to limit.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class DryboxBinarySensorDescription(BinarySensorEntityDescription):
    """Describes a Drybox binary sensor."""

    value_fn: Callable[[DryboxData], bool | None]


BINARY_SENSORS: tuple[DryboxBinarySensorDescription, ...] = (
    DryboxBinarySensorDescription(
        key="cloud_connected",
        translation_key="cloud_connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.get("cloud_connected"),
    ),
    DryboxBinarySensorDescription(
        key="rs485_connected",
        translation_key="rs485_connected",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda data: data.get("rs485_connected"),
    ),
    DryboxBinarySensorDescription(
        key="filter_change_needed",
        translation_key="filter_change_needed",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda data: (
            None if (value := data.setting("s10")) is None else value == 1
        ),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DryboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Drybox binary sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        DryboxBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
        if description.value_fn(coordinator.data) is not None
    )


class DryboxBinarySensor(DryboxEntity, BinarySensorEntity):
    """A single Drybox binary sensor."""

    entity_description: DryboxBinarySensorDescription

    @property
    def is_on(self) -> bool | None:
        """Return true if the binary sensor is on."""
        return self.entity_description.value_fn(self.coordinator.data)
