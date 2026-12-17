"""Sensor platform for Drybox."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.typing import StateType

from .coordinator import DryboxConfigEntry
from .entity import DryboxEntity

# Coordinator-based platform: no per-entity polling to limit.
PARALLEL_UPDATES = 0

# Up to 4 onboard sensors (temp + RH each), created only if the device reports them.
MAX_ONBOARD_SENSORS = 4


@dataclass(frozen=True, kw_only=True)
class DryboxSensorDescription(SensorEntityDescription):
    """Describes a Drybox sensor; `key` is also its field in the snapshot."""

    always_create: bool = True


SENSORS: tuple[DryboxSensorDescription, ...] = (
    DryboxSensorDescription(
        key="rh_pct",
        native_unit_of_measurement=PERCENTAGE,
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    DryboxSensorDescription(
        key="temp_c",
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    DryboxSensorDescription(
        key="rssi_dbm",
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
    DryboxSensorDescription(
        key="device_time",
        translation_key="device_time",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
    ),
)


def _onboard_descriptions() -> tuple[DryboxSensorDescription, ...]:
    """Build the temperature + humidity descriptions for each onboard sensor."""
    descriptions: list[DryboxSensorDescription] = []
    for index in range(MAX_ONBOARD_SENSORS):
        placeholders = {"index": str(index)}
        descriptions.append(
            DryboxSensorDescription(
                key=f"onboard_sensor_{index}_temp_c",
                translation_key="onboard_temperature",
                translation_placeholders=placeholders,
                native_unit_of_measurement=UnitOfTemperature.CELSIUS,
                device_class=SensorDeviceClass.TEMPERATURE,
                state_class=SensorStateClass.MEASUREMENT,
                always_create=False,
            )
        )
        descriptions.append(
            DryboxSensorDescription(
                key=f"onboard_sensor_{index}_rh_pct",
                translation_key="onboard_humidity",
                translation_placeholders=placeholders,
                native_unit_of_measurement=PERCENTAGE,
                device_class=SensorDeviceClass.HUMIDITY,
                state_class=SensorStateClass.MEASUREMENT,
                always_create=False,
            )
        )
    return tuple(descriptions)


ONBOARD_SENSORS = _onboard_descriptions()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: DryboxConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Drybox sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        DryboxSensor(coordinator, description)
        for description in (*SENSORS, *ONBOARD_SENSORS)
        if description.always_create or description.key in coordinator.data.raw
    )


class DryboxSensor(DryboxEntity, SensorEntity):
    """A single Drybox sensor."""

    entity_description: DryboxSensorDescription

    @property
    def native_value(self) -> StateType:
        """Return the value from the latest snapshot."""
        return self.coordinator.data.get(self.entity_description.key)
