"""Async client and parsers for the device's local HTTP API.

Developed and tested against DH Rev5873 (AmroxController 1.1.5873).
Endpoints (all GET): /d (JSON display), /gs (JSON settings), /status (HTML readout),
and /cs (plain-text control and settings writes). See docs/HTTP_API.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import logging
import re
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

_SS_RE = re.compile(r"(-?\d+)\s*%\s*([+-]?\d+)\s*C")
_ROW_RE = re.compile(
    r"<label>(?P<label>.*?)</label>\s*"
    r'<div class="ro-box(?P<cls>[^"]*)">(?P<val>.*?)</div>',
    re.DOTALL,
)
_SENSOR_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*°C,\s*(-?\d+(?:\.\d+)?)\s*%RH")
_RSSI_RE = re.compile(r"(-?\d+)\s*dBm")
_INDEX_RE = re.compile(r"(\d+)")
_SCHEME_RE = re.compile(r"^[a-z][a-z0-9+.-]*://", re.IGNORECASE)

LED_COLOR = {
    "L0": "yellow",
    "L1": "red",
    "L2": "green",
    "L3": "yellow",
    "L4": "red",
    "L5": "green",
    "L6": "brown",
    "L7": "blue",
    "L8": "grey",
}
# /status status-* class -> normalized mode the device is currently in
CLASS_TO_MODE = {
    "status-auto-on": "auto",
    "status-auto-off": "auto",
    "status-forced": "on",
    "status-blocked": "off",
}
# normalized mode -> /cs value written to g=F / g=H
MODE_TO_VALUE = {"auto": 0, "off": 1, "on": 2}
STATIC_COOKIE = "sessionid=valid"

_AUTH_STATUSES = (401, 403)


def normalize_host(host: str) -> str:
    """Reduce user input like 'http://1.2.3.4/' to a bare host[:port]."""
    return _SCHEME_RE.sub("", host.strip()).split("/", 1)[0]


def _unescape(text: str) -> str:
    return (
        text.replace("&deg;", "°")
        .replace("&nbsp;", " ")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .strip()
    )


def _to_int(value: str) -> int | None:
    try:
        return int(value)
    except ValueError:
        return None


def parse_display(payload: dict[str, Any]) -> dict[str, Any]:
    """Parse the /d JSON (main-screen mirror) into a flat dict."""
    out: dict[str, Any] = {}
    if match := _SS_RE.search(str(payload.get("ss", ""))):
        out["rh_pct"] = int(match.group(1))
        out["temp_c"] = int(match.group(2))
    out["leds"] = {
        key: LED_COLOR.get(payload[key], payload[key])
        for key in ("led1", "led2", "led3")
        if key in payload
    }
    out["ws"] = payload.get("WS")
    out["wa"] = payload.get("WA")
    out["wt"] = payload.get("WT")
    return out


def parse_settings(payload: dict[str, Any]) -> dict[str, Any]:
    """Parse the /gs JSON (settings, raw modes, device clock) into a flat dict."""
    return {
        "settings": {k: v for k, v in payload.items() if k.startswith("s")},
        "device_time": payload.get("s11"),
        "fan_mode_raw": payload.get("F"),
        "dehum_mode_raw": payload.get("H"),
    }


def parse_status_html(html: str) -> dict[str, Any]:
    """Parse the /status HTML fragment into a flat dict."""
    out: dict[str, Any] = {}
    for match in _ROW_RE.finditer(html):
        label = _unescape(match.group("label"))
        cls = match.group("cls").strip()
        val = _unescape(match.group("val"))
        if label == "Rh %":
            out["rh_pct"] = _to_int(val)
        elif label.startswith("T "):
            out["temp_c"] = _to_int(val)
        elif label == "Dehumidifier":
            out["dehumidifier_state"] = val
            out["dehumidifier_class"] = cls or None
            out["dehum_mode"] = CLASS_TO_MODE.get(cls)
        elif label == "Fan":
            out["fan_state"] = val
            out["fan_class"] = cls or None
            out["fan_mode"] = CLASS_TO_MODE.get(cls)
        elif label.startswith("ID"):
            out["mac"] = val or None
        elif label == "RSSI":
            if rssi := _RSSI_RE.search(val):
                out["rssi_dbm"] = int(rssi.group(1))
        elif label == "Cloud connected":
            out["cloud_connected"] = val.lower().startswith("yes")
        elif label == "RS485 connected":
            out["rs485_connected"] = val.lower().startswith("yes")
        elif label == "Fw":
            out["fw"] = val or None
        elif label.startswith("On board sensor"):
            index = _INDEX_RE.search(label)
            reading = _SENSOR_RE.search(val)
            if index and reading:
                prefix = f"onboard_sensor_{int(index.group(1))}"
                out[f"{prefix}_temp_c"] = float(reading.group(1))
                out[f"{prefix}_rh_pct"] = float(reading.group(2))
    return out


@dataclass
class DryboxData:
    """Normalized snapshot merged from /d + /gs + /status."""

    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def mac(self) -> str | None:
        """Return the device MAC address as reported by /status."""
        return self.raw.get("mac")

    def setting(self, name: str) -> int | None:
        """Return one raw integer setting from /gs (e.g. "s5"), if reported."""
        value = self.raw.get("settings", {}).get(name)
        return value if isinstance(value, int) else None

    def get(self, key: str, default: Any = None) -> Any:
        """Return one field of the snapshot."""
        return self.raw.get(key, default)


class DryboxApiError(Exception):
    """Raised on communication failure."""


class DryboxAuthError(DryboxApiError):
    """Raised when the device rejects the password or requires one."""


class DryboxClient:
    """Minimal async client. `password` is only needed for units with htpwd set."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        password: str | None = None,
        timeout: float = 10.0,
    ) -> None:
        """Initialize the client."""
        self._session = session
        self._host = normalize_host(host)
        self._password = password
        self._timeout = aiohttp.ClientTimeout(total=timeout)
        self._cookie: str | None = None

    @property
    def base(self) -> str:
        """Return the base URL of the device."""
        return f"http://{self._host}"

    async def _login(self) -> None:
        """POST /chkpass with the password; cache the returned session cookie."""
        if not self._password:
            return
        try:
            async with self._session.post(
                f"{self.base}/chkpass",
                data=self._password.encode(),
                timeout=self._timeout,
            ) as resp:
                body = (await resp.text()).strip()
                set_cookie = resp.headers.get("Set-Cookie", "")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise DryboxApiError(f"Login failed: {err!r}") from err
        if body != "OK":
            raise DryboxAuthError("Wrong password")
        # Prefer the cookie the device returned; fall back to the known value.
        self._cookie = set_cookie.split(";")[0] if "=" in set_cookie else STATIC_COOKIE

    async def _request(self, path: str) -> tuple[int, str]:
        """GET a path; return (status, body). Body is empty on an auth status."""
        headers = {"Cookie": self._cookie} if self._cookie else {}
        try:
            async with self._session.get(
                self.base + path, headers=headers, timeout=self._timeout
            ) as resp:
                if resp.status in _AUTH_STATUSES:
                    return resp.status, ""
                resp.raise_for_status()
                return resp.status, await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise DryboxApiError(f"GET {path} failed: {err!r}") from err

    async def _get_text(self, path: str) -> str:
        """GET a path, logging in (again) once if the device asks for it."""
        status, text = await self._request(path)
        if status in _AUTH_STATUSES and self._password:
            self._cookie = None
            await self._login()
            status, text = await self._request(path)
        if status in _AUTH_STATUSES:
            raise DryboxAuthError(f"GET {path} requires login ({status})")
        return text

    async def _get_json(self, path: str) -> dict[str, Any] | None:
        """GET a JSON object; return None (and log) if the body is not one."""
        text = await self._get_text(path)
        try:
            payload = json.loads(text)
        except ValueError as err:
            _LOGGER.debug("Parsing %s failed: %s", path, err)
            return None
        if not isinstance(payload, dict):
            _LOGGER.debug("Unexpected %s payload: %r", path, payload)
            return None
        return payload

    async def async_validate(self) -> str | None:
        """Probe the device for the config flow; return its MAC if available."""
        await self._login()
        status = parse_status_html(await self._get_text("/status"))
        if not status:
            raise DryboxApiError("No Drybox status rows in /status response")
        return status.get("mac")

    async def async_get_data(self) -> DryboxData:
        """Fetch /d, /gs and /status and merge them into one snapshot."""
        merged: dict[str, Any] = {}
        if (display := await self._get_json("/d")) is not None:
            merged.update(parse_display(display))
        if (settings := await self._get_json("/gs")) is not None:
            merged.update(parse_settings(settings))
        # /status is the richest source and wins over the rounded /d values.
        merged.update(parse_status_html(await self._get_text("/status")))
        return DryboxData(raw=merged)

    async def async_set_setting(self, name: str, value: int) -> None:
        """Write one /gs setting (e.g. "s5"); the device answers OK or a reason."""
        reply = (await self._get_text(f"/cs?{name}={value}")).strip()
        if reply != "OK":
            raise DryboxApiError(f"Device rejected {name}={value}: {reply[:80]}")

    async def async_reset_filter(self) -> None:
        """Tell the device the filter was changed (resets its filter counter)."""
        await self._get_text("/cs?g=B&v=2")

    async def async_set_mode(self, group: str, mode: str) -> None:
        """Write a mode. group is 'F' (fan) or 'H' (dehumidifier); mode auto/off/on."""
        await self._get_text(f"/cs?g={group}&v={MODE_TO_VALUE[mode]}")
