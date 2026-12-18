"""Config flow: the reauth path that ConfigEntryAuthFailed starts."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nefit_easy.api import NefitAuthError, NefitError
from custom_components.nefit_easy.const import (
    CONF_ACCESS_KEY,
    CONF_PASSWORD,
    CONF_SERIAL_NUMBER,
    DOMAIN,
)

# Serialize forms the way the frontend does: HA 2026.x renders data_schema
# with probatio.to_field_list, older releases with voluptuous_serialize.
try:
    from probatio import to_field_list as serialize_schema
except ImportError:  # Home Assistant before the probatio switch
    from voluptuous_serialize import convert as serialize_schema

_VALIDATE = "custom_components.nefit_easy.config_flow._validate"


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="123456789",
        title="Nefit Easy 123456789",
        data={
            CONF_SERIAL_NUMBER: "123456789",
            CONF_ACCESS_KEY: "oldkey",
            CONF_PASSWORD: "oldpass",
        },
    )
    entry.add_to_hass(hass)
    return entry


def _assert_secrets_masked(result) -> None:
    """Access key and password are password fields, never plain text."""
    fields = {str(key): value for key, value in result["data_schema"].schema.items()}
    for name in (CONF_ACCESS_KEY, CONF_PASSWORD):
        assert fields[name].config["type"] == "password", name
    for key in result["data_schema"].schema:
        if str(key) in (CONF_ACCESS_KEY, CONF_PASSWORD):
            assert key.default is vol.UNDEFINED  # no secret pre-filled


async def test_user_step_masks_secrets(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    serialize_schema(result["data_schema"], custom_serializer=cv.custom_serializer)
    _assert_secrets_masked(result)


async def _start_reauth(hass: HomeAssistant, entry: MockConfigEntry):
    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["serial"] == "123456789"
    serialize_schema(result["data_schema"], custom_serializer=cv.custom_serializer)
    _assert_secrets_masked(result)
    return result


async def test_reauth_updates_credentials_and_reloads(
    hass: HomeAssistant, entry: MockConfigEntry
) -> None:
    result = await _start_reauth(hass, entry)
    with (
        patch(_VALIDATE, AsyncMock()) as validate,
        patch(
            "homeassistant.config_entries.ConfigEntries.async_reload",
            AsyncMock(return_value=True),
        ) as reload,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ACCESS_KEY: "newkey", CONF_PASSWORD: "newpass"}
        )
        await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    validate.assert_awaited_once_with(hass, "123456789", "newkey", "newpass")
    assert entry.data == {
        CONF_SERIAL_NUMBER: "123456789",
        CONF_ACCESS_KEY: "newkey",
        CONF_PASSWORD: "newpass",
    }
    reload.assert_awaited_once_with(entry.entry_id)


@pytest.mark.parametrize(
    ("error", "expected"),
    [(NefitAuthError("bad"), "invalid_auth"), (NefitError("down"), "cannot_connect")],
)
async def test_reauth_errors_keep_the_form(
    hass: HomeAssistant, entry: MockConfigEntry, error: Exception, expected: str
) -> None:
    result = await _start_reauth(hass, entry)
    with patch(_VALIDATE, AsyncMock(side_effect=error)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_ACCESS_KEY: "k", CONF_PASSWORD: "wrong"}
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}
    assert entry.data[CONF_PASSWORD] == "oldpass"  # unchanged
