"""Config flow for Drybox."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.device_registry import format_mac

from .api import DryboxApiError, DryboxAuthError, DryboxClient, normalize_host
from .const import DEFAULT_NAME, DOMAIN

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_PASSWORD): str,
    }
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): str})


class DryboxConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Drybox."""

    VERSION = 1

    async def _async_probe(
        self, host: str, password: str | None, errors: dict[str, str]
    ) -> tuple[bool, str | None]:
        """Try to reach the device; return (ok, mac) and fill `errors` on failure."""
        client = DryboxClient(async_get_clientsession(self.hass), host, password)
        try:
            mac = await client.async_validate()
        except DryboxAuthError:
            errors["base"] = "invalid_auth"
        except DryboxApiError:
            errors["base"] = "cannot_connect"
        else:
            return True, mac
        return False, None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = normalize_host(user_input[CONF_HOST])
            password = user_input.get(CONF_PASSWORD) or None
            ok, mac = await self._async_probe(host, password, errors)
            if ok:
                if mac:
                    await self.async_set_unique_id(format_mac(mac))
                    self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                else:
                    self._async_abort_entries_match({CONF_HOST: host})
                data = {CONF_HOST: host}
                if password:
                    data[CONF_PASSWORD] = password
                return self.async_create_entry(
                    title=f"{DEFAULT_NAME} ({host})", data=data
                )

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle the device rejecting the stored password."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the new web password."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            password = user_input[CONF_PASSWORD]
            ok, _ = await self._async_probe(entry.data[CONF_HOST], password, errors)
            if ok:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: password}
                )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            description_placeholders={"host": entry.data[CONF_HOST]},
            errors=errors,
        )
