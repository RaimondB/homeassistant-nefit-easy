"""High-level Nefit/Bosch Easy client.

Wraps the XMPP transport with HTTP-in-stanza framing, AES body crypto, a
single-flight lock (the cloud allows one in-flight request) and typed
errors. This is the only surface the HA layer talks to.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import date
from functools import partial
from typing import TYPE_CHECKING, Any

from ..const import (
    CONNECTION_BACKEND_UNREACHABLE,
    CONNECTION_OK,
    CONNECTION_THERMOSTAT_OFFLINE,
    GAS_SENTINEL_DATE,
    URI_GASUSAGE_PAGE,
    URI_GASUSAGE_POINTER,
)
from .crypto import NefitCrypto
from .errors import (
    NefitAuthError,
    NefitConnectionError,
    NefitPasswordError,
    NefitTimeoutError,
)
from .xmpp import NefitXMPP

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)

_REQUEST_TIMEOUT = 30.0
# A session that stops answering is as dead as a dropped one. The 2026-10-21
# outage began with "No response from Nefit gateway" before the stream closed.
_MAX_CONSECUTIVE_TIMEOUTS = 2
_USER_AGENT = "NefitEasy"

# Connection attempts are spaced, because a backend that is hit too often
# drops the session again. After a drop the first reconnect waits a minute,
# then each failure doubles the wait, up to five minutes (ten added up to ten
# minutes of lag after the backend came back, 2026-11-04).
_RECONNECT_FIRST_DELAY = 60.0
_RECONNECT_MAX_DELAY = 300.0
# The coordinator polls once a minute; the slack keeps a poll that fires a
# few milliseconds early from being turned away for a whole interval.
_RECONNECT_SLACK = 5.0


class ReconnectGate:
    """When the next connection attempt to one boiler may be made.

    Kept per serial number for the life of the process, so a config-entry
    reload (manual, or an automation's self-heal) does not reset the backoff
    and start hammering the backend afresh.
    """

    def __init__(self) -> None:
        self.failures = 0
        self.not_before = 0.0
        self.clock = time.monotonic

    def check(self) -> None:
        wait = self.not_before - self.clock()
        if wait > _RECONNECT_SLACK:
            raise NefitConnectionError(
                f"Waiting {wait:.0f}s before reconnecting to the Nefit backend"
            )

    def lost(self) -> None:
        """A live session went away: give the backend a minute first."""
        self.not_before = max(self.not_before, self.clock() + _RECONNECT_FIRST_DELAY)

    def failed(self) -> None:
        delay = min(_RECONNECT_FIRST_DELAY * 2**self.failures, _RECONNECT_MAX_DELAY)
        self.failures += 1
        self.not_before = self.clock() + delay
        _LOGGER.warning(
            "Nefit connection attempt %d failed; next attempt in %.0fs",
            self.failures,
            delay,
        )

    def succeeded(self) -> None:
        self.failures = 0


_GATES: dict[str, ReconnectGate] = {}


def reset_backoff(serial_number: str) -> None:
    """Allow the next connection attempt to this boiler right away.

    For a check a person starts by hand: the pause after earlier failures
    protects the backend from automatic retries, not from the user.
    """
    _GATES.pop(serial_number, None)


async def async_create_client(
    hass: HomeAssistant, serial_number: str, access_key: str, password: str
) -> NefitClient:
    """Build a NefitClient off the event loop, bound to HA's loop.

    slixmpp's ClientXMPP.__init__ creates an ssl.SSLContext, which does
    blocking disk I/O (load_default_certs / set_default_verify_paths), so
    construction is offloaded to an executor. But slixmpp also binds to
    the event loop at construction time — in a worker thread that would
    be a dead loop. Capture HA's running loop here and inject it
    explicitly so slixmpp schedules its connection on the right loop.
    """
    loop = asyncio.get_running_loop()
    return await hass.async_add_executor_job(
        partial(NefitClient, serial_number, access_key, password, loop=loop)
    )


class NefitClient:
    """Connected, single-flight Nefit Easy API client."""

    def __init__(
        self,
        serial_number: str,
        access_key: str,
        password: str,
        *,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        self._xmpp = NefitXMPP(serial_number, access_key, password, loop=loop)
        self._crypto = NefitCrypto(access_key, password)
        self._lock = asyncio.Lock()
        self._response: asyncio.Future[str] | None = None
        self._timeouts = 0
        self._gate = _GATES.setdefault(serial_number, ReconnectGate())
        self._had_session = False
        self._state = CONNECTION_OK
        self._state_listeners: list[Callable[[], None]] = []
        self._xmpp.set_message_callback(self._on_body)

    # -- connection state ----------------------------------------------
    @property
    def connection_state(self) -> str:
        """ok, thermostat_offline or backend_unreachable (const.CONNECTION_*)."""
        return self._state

    def add_state_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        """Call ``listener`` on every state change; returns the remover.

        The coordinator stops notifying entities while polls keep failing,
        which is exactly when this state changes.
        """
        self._state_listeners.append(listener)
        return lambda: self._state_listeners.remove(listener)

    def _set_state(self, state: str) -> None:
        if state == self._state:
            return
        self._state = state
        for listener in list(self._state_listeners):
            listener()

    async def connect(self) -> None:
        await self._gated(self._xmpp.async_connect)

    async def _gated(self, attempt: Callable[[], Awaitable[None]]) -> None:
        self._gate.check()
        try:
            await attempt()
        except Exception:
            self._gate.failed()
            self._set_state(CONNECTION_BACKEND_UNREACHABLE)
            raise
        self._gate.succeeded()
        self._set_state(CONNECTION_OK)
        self._had_session = True
        self._timeouts = 0

    async def disconnect(self) -> None:
        await self._xmpp.async_disconnect()

    # -- transport callback ----------------------------------------------
    def _on_body(self, body: str) -> None:
        if self._response is not None and not self._response.done():
            self._response.set_result(body)

    # -- HTTP-in-stanza framing ------------------------------------------
    @staticmethod
    def _parse_http(raw: str) -> tuple[int, dict[str, str], str]:
        head, _, body = raw.partition("\r\r")
        if "\r\r" not in raw:  # some gateways use \n
            head, _, body = raw.partition("\n\n")
        lines = head.replace("\r", "\n").splitlines()
        status = int(lines[0].split(" ")[1]) if lines else 0
        headers = {}
        for line in lines[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        return status, headers, body.strip()

    async def _ensure_session(self) -> None:
        """Reconnect when the XMPP session is gone (dropped or unresponsive).

        A failed or not-yet-allowed reconnect raises NefitConnectionError, so
        the coordinator marks the poll failed and tries again on a later
        interval, once the reconnect gate allows it — no restart of Home
        Assistant needed.
        """
        if self._xmpp.session_live:
            self._had_session = True
            return
        if self._had_session:
            self._had_session = False
            self._gate.lost()
        self._set_state(CONNECTION_BACKEND_UNREACHABLE)
        self._gate.check()
        _LOGGER.info("No live XMPP session; reconnecting to the Nefit backend")
        failed = self._gate.failures
        await self._gated(self._xmpp.async_reconnect)
        # WARNING, not INFO: Home Assistant hands only WARNING and up to
        # automations (system_log_event), and a drop that recovered by itself
        # should leave a trace that outlives the log.
        _LOGGER.warning(
            "Reconnected to the Nefit backend after %d failed attempt(s)", failed
        )

    async def _request(self, message: str) -> str:
        async with self._lock:
            await self._ensure_session()
            loop = asyncio.get_running_loop()
            self._response = loop.create_future()
            # Log the request line + headers only (never the encrypted
            # body), with control chars made visible.
            head = message.split("\r\n\r\n", 1)[0].split("\r\r", 1)[0]
            _LOGGER.debug(
                "--> request:\n%s",
                head.replace("\r", "\\r").replace("\n", "\\n\n"),
            )
            try:
                self._xmpp.send_body(message)
                async with asyncio.timeout(_REQUEST_TIMEOUT):
                    raw = await self._response
            except TimeoutError as err:
                self._timeouts += 1
                if self._timeouts >= _MAX_CONSECUTIVE_TIMEOUTS:
                    await self._on_silence()
                raise NefitTimeoutError("No response from Nefit gateway") from err
            finally:
                self._response = None
            self._timeouts = 0
            if self._state == CONNECTION_THERMOSTAT_OFFLINE:
                _LOGGER.warning("The Nefit thermostat answers again")
            self._set_state(CONNECTION_OK)
            _LOGGER.debug(
                "<-- response (%d bytes):\n%s",
                len(raw),
                raw.replace("\r", "\\r").replace("\n", "\\n\n")[:2000],
            )
            return raw

    async def _on_silence(self) -> None:
        """Requests go unanswered: is it the session, or the thermostat?

        The thermostat reaches the backend over its own Wi-Fi. When it drops
        off, our session stays fine and only its answers stop; a reconnect
        then only cost a backoff window after the thermostat was back
        (2026-11-04: about 8 needless reconnects in one outage). So keep the
        session while the server still answers, and keep asking once a poll.
        """
        if await self._xmpp.async_server_alive():
            if self._state != CONNECTION_THERMOSTAT_OFFLINE:
                _LOGGER.warning(
                    "The Bosch backend answers but the Nefit thermostat does not "
                    "(%d requests unanswered); keeping the session",
                    self._timeouts,
                )
            self._set_state(CONNECTION_THERMOSTAT_OFFLINE)
            return
        _LOGGER.warning(
            "%d requests in a row unanswered; reconnecting on the next one",
            self._timeouts,
        )
        self._xmpp.mark_dead()
        self._set_state(CONNECTION_BACKEND_UNREACHABLE)

    async def get(self, uri: str) -> Any:
        """GET a Nefit endpoint and return the decoded JSON value."""
        msg = f"GET {uri} HTTP/1.1\rUser-Agent: {_USER_AGENT}\r\r"
        status, headers, body = self._parse_http(await self._request(msg))
        if status == 401 or status == 403:
            raise NefitAuthError(f"Unauthorized for {uri}")
        if status != 200:
            _LOGGER.error(
                "GET %s -> HTTP %s; headers=%s body=%r",
                uri,
                status,
                headers,
                body[:500],
            )
            raise NefitConnectionError(f"GET {uri} -> HTTP {status}: {body[:200]}")
        if "application/json" in headers.get("content-type", ""):
            try:
                return json.loads(self._crypto.decrypt(body))
            except json.JSONDecodeError as err:
                # Non-JSON after decrypt strongly implies bad credentials.
                raise NefitPasswordError(
                    "Password rejected: the thermostat's reply can't be decrypted "
                    "with it (the access key was accepted)"
                ) from err
        return body

    async def put(self, uri: str, data: Any) -> dict[str, str]:
        """PUT JSON ``data`` to a Nefit endpoint."""
        # The Bosch gateway expects the compact JSON the reference client
        # sends (e.g. {"value":19}); json.dumps' default ", "/": "
        # separators are rejected with HTTP 400.
        payload = (
            data if isinstance(data, str) else json.dumps(data, separators=(",", ":"))
        )
        encrypted = self._crypto.encrypt(payload)
        # Reference-style \r separators; send_body() rewrites each \r to
        # the literal "&#13;\n" so the gateway sees CRLF (matches
        # nefit-easy-core exactly).
        msg = "\r".join(
            [
                f"PUT {uri} HTTP/1.1",
                "Content-Type: application/json",
                f"Content-Length: {len(encrypted)}",
                f"User-Agent: {_USER_AGENT}",
                "",
                encrypted,
            ]
        )
        status, headers, body = self._parse_http(await self._request(msg))
        if status in (401, 403):
            raise NefitAuthError(f"Unauthorized for {uri}")
        if status >= 300:
            _LOGGER.error(
                "PUT %s -> HTTP %s; sent Content-Length=%d "
                "payload=%r; response headers=%s body=%r",
                uri,
                status,
                len(encrypted),
                payload,
                headers,
                body[:500],
            )
            raise NefitConnectionError(f"PUT {uri} -> HTTP {status}: {body[:200]}")
        return {"status": "ok"}

    async def set_temperature(self, value: float) -> dict[str, str]:
        """Set the manual room setpoint.

        A lone write to temperatureRoomManual is rejected (HTTP 400); the
        backend requires the full manual-override sequence, matching the
        reference nefit-easy-commands implementation. Requests are
        serialized by the single-flight lock in ``put``.
        """
        # Match the reference wire format: whole numbers as ints (19, not
        # 19.0), halves as floats (19.5).
        num: float | int = float(value)
        if num.is_integer():
            num = int(num)
        data = {"value": num}
        await self.put("/heatingCircuits/hc1/temperatureRoomManual", data)
        await self.put(
            "/heatingCircuits/hc1/manualTempOverride/status", {"value": "on"}
        )
        await self.put("/heatingCircuits/hc1/manualTempOverride/temperature", data)
        return {"status": "ok"}

    @staticmethod
    def _dhw_uri(user_mode: str | None) -> str:
        """Hot-water endpoint depends on the active program mode."""
        return (
            "/dhwCircuits/dhwA/dhwOperationClockMode"
            if user_mode == "clock"
            else "/dhwCircuits/dhwA/dhwOperationManualMode"
        )

    async def get_hot_water_supply(self, user_mode: str | None) -> str | None:
        """Return the hot-water supply setting ("on"/"off")."""
        result = await self.get(self._dhw_uri(user_mode))
        return result.get("value") if isinstance(result, dict) else None

    async def set_hot_water_supply(
        self, on: bool, user_mode: str | None
    ) -> dict[str, str]:
        """Enable/disable hot-water supply (program-mode aware)."""
        return await self.put(
            self._dhw_uri(user_mode), {"value": "on" if on else "off"}
        )

    # -- Gas-usage history (Phase 3) -------------------------------------
    async def gas_usage_pointer(self) -> int:
        """Number of recorded gas-usage days available on the device."""
        result = await self.get(URI_GASUSAGE_POINTER)
        return int(result["value"]) if isinstance(result, dict) else 0

    async def gas_usage(self, page: int) -> list[dict[str, Any]]:
        """Return one page (≤32) of daily gas-usage records.

        Each record: ``{date: date, ch_kwh: float, hw_kwh: float,
        outdoor_temp: float}``. The device pads unused slots with the
        sentinel date ``255-256-65535``; those and any malformed rows are
        skipped (logged, not fatal) so a partial page still yields data.
        """
        result = await self.get(URI_GASUSAGE_PAGE.format(page=page))
        rows = result.get("value") or [] if isinstance(result, dict) else []
        days: list[dict[str, Any]] = []
        for row in rows:
            raw_date = row.get("d")
            if raw_date == GAS_SENTINEL_DATE:
                continue
            try:
                day, month, year = (int(p) for p in raw_date.split("-"))
                days.append(
                    {
                        "date": date(year, month, day),
                        "ch_kwh": float(row["ch"]),
                        "hw_kwh": float(row["hw"]),
                        "outdoor_temp": float(row["T"]) / 10.0,
                    }
                )
            except (AttributeError, KeyError, TypeError, ValueError):
                _LOGGER.warning("Skipping malformed gas-usage row: %r", row)
        return days

    async def set_fireplace_mode(self, on: bool) -> dict[str, str]:
        """Enable/disable fireplace mode."""
        return await self.put(
            "/ecus/rrc/userprogram/fireplacefunction",
            {"value": "on" if on else "off"},
        )
