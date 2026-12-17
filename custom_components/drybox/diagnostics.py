"""Diagnostics support for Drybox."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD
from homeassistant.core import HomeAssistant

from .coordinator import DryboxConfigEntry

TO_REDACT = {CONF_PASSWORD, "mac"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: DryboxConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    return {
        "entry": async_redact_data(dict(entry.data), TO_REDACT),
        "data": async_redact_data(entry.runtime_data.data.raw, TO_REDACT),
    }
