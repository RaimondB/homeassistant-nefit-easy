"""Config, options and reauth flow for Nefit/Bosch Easy."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    NefitAccessKeyError,
    NefitAuthError,
    NefitError,
    NefitPasswordError,
    async_create_client,
    reset_backoff,
)
from .const import (
    CONF_ACCESS_KEY,
    CONF_IMPORT_GAS_HISTORY,
    CONF_PASSWORD,
    CONF_SCAN_INTERVAL,
    CONF_SERIAL_NUMBER,
    DEFAULT_IMPORT_GAS_HISTORY,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MIN_SCAN_INTERVAL,
    URI_FIRMWARE,
)

_LOGGER = logging.getLogger(__name__)


async def _validate(
    hass: HomeAssistant, serial: str, access_key: str, password: str
) -> None:
    """Connect and do one firmware GET to prove the credentials work."""
    reset_backoff(serial)
    client = await async_create_client(hass, serial, access_key, password)
    try:
        await client.connect()
        await client.get(URI_FIRMWARE)
    finally:
        await client.disconnect()


async def _check(
    hass: HomeAssistant, serial: str, user_input: dict[str, Any]
) -> dict[str, str]:
    """Check the credentials; return the form errors, empty when they work.

    The login uses only the serial number and access key, the password only
    decrypts the thermostat's replies, so we can tell which one is wrong.
    """
    try:
        await _validate(
            hass, serial, user_input[CONF_ACCESS_KEY], user_input[CONF_PASSWORD]
        )
    except NefitError as err:
        # The error texts never contain the credentials.
        _LOGGER.warning("Checking the Nefit credentials failed: %s", err)
        if isinstance(err, NefitAccessKeyError):
            return {"base": "invalid_access_key"}
        if isinstance(err, NefitPasswordError):
            return {"base": "invalid_password"}
        if isinstance(err, NefitAuthError):
            return {"base": "invalid_auth"}
        return {"base": "cannot_connect"}
    return {}


# Access key and password are secrets: masked in the dialog.
_SECRET = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class NefitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the UI configuration flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            serial = user_input[CONF_SERIAL_NUMBER]
            await self.async_set_unique_id(serial)
            self._abort_if_unique_id_configured()
            errors = await _check(self.hass, serial, user_input)
            if not errors:
                return self.async_create_entry(
                    title=f"Nefit Easy {serial}", data=user_input
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_SERIAL_NUMBER): TextSelector(),
                vol.Required(CONF_ACCESS_KEY): _SECRET,
                vol.Required(CONF_PASSWORD): _SECRET,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Credentials stopped working (ConfigEntryAuthFailed): ask again."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the access key and password, check them, update the entry.

        The serial number stays: it is the entry's unique ID.
        """
        entry = self._get_reauth_entry()
        serial = entry.data[CONF_SERIAL_NUMBER]
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = await _check(self.hass, serial, user_input)
            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_ACCESS_KEY: user_input[CONF_ACCESS_KEY],
                        CONF_PASSWORD: user_input[CONF_PASSWORD],
                    },
                )

        # No pre-filled access key: secrets don't go back to the browser.
        schema = vol.Schema(
            {
                vol.Required(CONF_ACCESS_KEY): _SECRET,
                vol.Required(CONF_PASSWORD): _SECRET,
            }
        )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=schema,
            errors=errors,
            description_placeholders={"serial": serial},
        )

    @staticmethod
    @callback
    def async_get_options_flow(entry: ConfigEntry) -> NefitOptionsFlow:
        return NefitOptionsFlow(entry)


class NefitOptionsFlow(OptionsFlowWithReload):
    """Scan-interval option with a hard 60s floor.

    Reloads the entry itself: an update listener would also fire on the
    reauth flow's credential update and reload the entry twice.
    """

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_SCAN_INTERVAL] < MIN_SCAN_INTERVAL:
                errors["base"] = "scan_interval_too_low"
            else:
                return self.async_create_entry(title="", data=user_input)

        current = self._entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        gas = self._entry.options.get(
            CONF_IMPORT_GAS_HISTORY, DEFAULT_IMPORT_GAS_HISTORY
        )
        schema = vol.Schema(
            {
                vol.Required(CONF_SCAN_INTERVAL, default=current): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL)
                ),
                vol.Optional(CONF_IMPORT_GAS_HISTORY, default=gas): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
