"""Shared base entity and device registration for Drybox."""

from __future__ import annotations

from homeassistant.helpers.device_registry import (
    CONNECTION_NETWORK_MAC,
    DeviceInfo,
    format_mac,
)
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_NAME, DOMAIN, MANUFACTURER, MODEL
from .coordinator import DryboxCoordinator


class DryboxEntity(CoordinatorEntity[DryboxCoordinator]):
    """Base class wiring entities to the coordinator and one device."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: DryboxCoordinator, description: EntityDescription
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.entity_description = description

        mac = coordinator.data.mac
        formatted_mac = format_mac(mac) if mac else None
        # Stable per-device id: the MAC if known, else the config entry id.
        device_id = formatted_mac or coordinator.config_entry.entry_id

        self._attr_unique_id = f"{device_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=DEFAULT_NAME,
            manufacturer=MANUFACTURER,
            model=MODEL,
            sw_version=coordinator.data.get("fw"),
            configuration_url=coordinator.client.base,
        )
        if formatted_mac:
            self._attr_device_info["connections"] = {
                (CONNECTION_NETWORK_MAC, formatted_mac)
            }
