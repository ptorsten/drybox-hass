"""DataUpdateCoordinator for Drybox."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import DryboxApiError, DryboxAuthError, DryboxClient, DryboxData
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type DryboxConfigEntry = ConfigEntry[DryboxCoordinator]


class DryboxCoordinator(DataUpdateCoordinator[DryboxData]):
    """Polls the device and shares one snapshot with all entities."""

    config_entry: DryboxConfigEntry

    def __init__(self, hass: HomeAssistant, entry: DryboxConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.client = DryboxClient(
            async_get_clientsession(hass),
            entry.data[CONF_HOST],
            entry.data.get(CONF_PASSWORD),
        )

    async def _async_update_data(self) -> DryboxData:
        """Fetch a fresh snapshot from the device."""
        try:
            return await self.client.async_get_data()
        except DryboxAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except DryboxApiError as err:
            raise UpdateFailed(str(err)) from err
