"""Config flow: the reauth path that ConfigEntryAuthFailed starts."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import config_validation as cv
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.nefit_easy.api import (
    NefitAccessKeyError,
    NefitAuthError,
    NefitConnectionError,
    NefitError,
    NefitPasswordError,
)
from custom_components.nefit_easy.api import client as client_mod
from custom_components.nefit_easy.const import (
    CONF_ACCESS_KEY,
    CONF_PASSWORD,
    CONF_SERIAL_NUMBER,
    CONNECTION_OK,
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
    [
        (NefitAccessKeyError("refused"), "invalid_access_key"),
        (NefitPasswordError("unreadable"), "invalid_password"),
        (NefitAuthError("bad"), "invalid_auth"),
        (NefitError("down"), "cannot_connect"),
    ],
)
async def test_reauth_errors_keep_the_form(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
    error: Exception,
    expected: str,
) -> None:
    result = await _start_reauth(hass, entry)
    with patch(_VALIDATE, AsyncMock(side_effect=error)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_ACCESS_KEY: "secretkey", CONF_PASSWORD: "wrongpass"},
        )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": expected}
    assert entry.data[CONF_PASSWORD] == "oldpass"  # unchanged
    # The reason is logged (issue #69), the credentials never are.
    assert f"Checking the Nefit credentials failed: {error}" in caplog.text
    assert "secretkey" not in caplog.text
    assert "wrongpass" not in caplog.text


class _Boiler:
    """Fake backend: replies decrypt only with the current password."""

    def __init__(self, mock_client: AsyncMock, password: str) -> None:
        self.password = password
        self.setups = 0
        self._good_get = mock_client.get.side_effect

    async def for_check(self, _hass, _serial, _access_key, password):
        client = AsyncMock()
        client.connection_state = CONNECTION_OK
        client.add_state_listener = MagicMock(return_value=lambda: None)

        def get(uri):
            if password != self.password:
                raise NefitPasswordError("unreadable")
            return self._good_get(uri)

        client.get.side_effect = get
        return client

    async def for_setup(self, *args):
        self.setups += 1
        return await self.for_check(*args)


@pytest.fixture
def boiler(mock_client: AsyncMock):
    boiler = _Boiler(mock_client, "oldpass")
    base = "custom_components.nefit_easy."
    with (
        patch(base + "async_create_client", boiler.for_setup),
        patch(base + "config_flow.async_create_client", boiler.for_check),
    ):
        yield boiler


async def _submit_reauth(hass: HomeAssistant, password: str):
    (flow,) = hass.config_entries.flow.async_progress_by_handler(DOMAIN)
    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_ACCESS_KEY: "oldkey", CONF_PASSWORD: password}
    )
    await hass.async_block_till_done()
    return result


async def test_password_change_while_running(
    hass: HomeAssistant,
    entry: MockConfigEntry,
    boiler: _Boiler,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Issue #69 end to end, with the real setup, check and reload."""
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED

    boiler.password = "newpass"  # changed in the app
    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator._last_poll = None  # the next regular poll, not a double refresh
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert (await _submit_reauth(hass, "typo"))["errors"] == {
        "base": "invalid_password"
    }
    result = await _submit_reauth(hass, "newpass")
    assert result["reason"] == "reauth_successful"
    assert entry.state is ConfigEntryState.LOADED
    assert entry.data[CONF_PASSWORD] == "newpass"
    assert boiler.setups == 2  # the first setup and exactly one reload
    assert "has an update listener" not in caplog.text
    assert not hass.config_entries.flow.async_progress_by_handler(DOMAIN)


async def test_password_change_before_a_restart(
    hass: HomeAssistant, entry: MockConfigEntry, boiler: _Boiler
) -> None:
    """Setup itself fails, so nothing of ours is loaded; reauth still reloads."""
    boiler.password = "newpass"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    assert (await _submit_reauth(hass, "newpass"))["reason"] == "reauth_successful"
    assert entry.state is ConfigEntryState.LOADED
    assert boiler.setups == 2


async def test_same_credentials_accepted_later_still_reload(
    hass: HomeAssistant, entry: MockConfigEntry, boiler: _Boiler
) -> None:
    """Unchanged entry data must not leave the failed entry as it is."""
    boiler.password = "temporarily different"
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    boiler.password = "oldpass"
    assert (await _submit_reauth(hass, "oldpass"))["reason"] == "reauth_successful"
    assert entry.state is ConfigEntryState.LOADED


async def test_check_ignores_the_retry_pause(hass: HomeAssistant) -> None:
    """Earlier failures must not block a check the user starts by hand."""
    from custom_components.nefit_easy.config_flow import _validate

    gate = client_mod._GATES.setdefault("123456789", client_mod.ReconnectGate())
    gate.failed()
    with pytest.raises(NefitConnectionError, match="Waiting"):
        gate.check()
    with (
        patch.object(client_mod.NefitXMPP, "async_connect", AsyncMock()) as connect,
        patch.object(client_mod.NefitClient, "get", AsyncMock(return_value={})),
    ):
        await _validate(hass, "123456789", "key", "pass")
    connect.assert_awaited_once()


async def test_changing_options_reloads_once(
    hass: HomeAssistant, entry: MockConfigEntry, boiler: _Boiler
) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await hass.config_entries.options.async_init(entry.entry_id)
    await hass.config_entries.options.async_configure(
        result["flow_id"], {"scan_interval": 120}
    )
    await hass.async_block_till_done()
    assert entry.options["scan_interval"] == 120
    assert entry.state is ConfigEntryState.LOADED
    assert boiler.setups == 2
