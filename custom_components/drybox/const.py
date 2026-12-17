"""Constants for the Drybox integration."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.const import Platform

DOMAIN = "drybox"

DEFAULT_NAME = "Drybox Dehumidifier"
MANUFACTURER = "Amrox"
MODEL = "Dehumidifier (HMI)"

SCAN_INTERVAL = timedelta(seconds=30)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]
