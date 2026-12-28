"""XMPP transport for the Nefit/Bosch Easy cloud protocol.

HTTP/1.1 GET/PUT requests are tunnelled inside XMPP <message> chat stanza
bodies; responses arrive the same way. Auth is SASL SCRAM-SHA-1 with a
derived JID and an access-key-prefixed password.

This module owns only the transport (connect, send-body, recv-body, ping,
reconnect). Body crypto and the request/response HTTP framing live in
``client.py``.
"""

from __future__ import annotations

import asyncio
import logging
import ssl
from collections.abc import Callable
from xml.etree import ElementTree as ET

import slixmpp
from slixmpp.exceptions import IqError, IqTimeout
from slixmpp.xmlstream.xmlstream import NotConnectedError

from ..const import (
    ACCESSKEY_PREFIX,
    DEFAULT_HOST,
    DEFAULT_PORT,
    RRC_CONTACT_PREFIX,
    RRC_GATEWAY_PREFIX,
)
from .errors import NefitAccessKeyError, NefitConnectionError

_LOGGER = logging.getLogger(__name__)

_PING_INTERVAL = 30.0
_SERVER_PING_TIMEOUT = 10.0

# SASL failures that say nothing about the credentials (RFC 6120, 6.5). Any
# other condition asks the user to sign in again: which one Bosch sends for a
# wrong access key isn't documented, and retrying that for ever would hide it.
_TRANSIENT_SASL_CONDITIONS = frozenset({"temporary-auth-failure", "aborted"})


class NefitXMPP(slixmpp.ClientXMPP):
    """Minimal XMPP client tuned for the Bosch Easy backend."""

    def __init__(
        self,
        serial_number: str,
        access_key: str,
        password: str,
        *,
        host: str = DEFAULT_HOST,
        port: int = DEFAULT_PORT,
        loop: asyncio.AbstractEventLoop | None = None,
    ) -> None:
        self._from = f"{RRC_CONTACT_PREFIX}{serial_number}@{host}"
        self._to = f"{RRC_GATEWAY_PREFIX}{serial_number}@{host}"
        # Inject Home Assistant's event loop explicitly. slixmpp binds to
        # the loop at construction time; since the client is built in an
        # executor thread (its __init__ does blocking SSL cert I/O), we
        # must pass HA's running loop in or slixmpp binds to a dead
        # worker-thread loop and connect() never runs.
        super().__init__(self._from, ACCESSKEY_PREFIX + access_key, loop=loop)

        self._host = host
        self._port = port
        self._message_cb: Callable[[str], None] | None = None
        # _ready resolves either way; _error carries the failure reason so
        # async_connect can raise instead of silently "succeeding".
        self._ready = asyncio.Event()
        self._error: Exception | None = None
        self._ping_task: asyncio.Task | None = None
        # True from session_start until the stream drops. The client checks it
        # before every request and reconnects when it is False: slixmpp does
        # not reconnect by itself, and before this a dropped stream left the
        # integration unavailable until HA restarted (2026-10-21, four days).
        self._session_live = False

        # Bosch only offers SCRAM-SHA-1; never fall back to PLAIN.
        self.plugin["feature_mechanisms"].unencrypted_plain = False

        # The Bosch backend speaks plaintext XMPP then upgrades via
        # STARTTLS on port 5222. slixmpp 1.15 tries *direct* TLS first by
        # default; against this server that handshake fails immediately
        # with WRONG_VERSION_NUMBER / RECORD_LAYER_FAILURE (it received
        # the plaintext stream header). Our connection_failed handler
        # treats that first failure as fatal, so slixmpp never reaches
        # its STARTTLS fallback. Force STARTTLS-only.
        self.enable_direct_tls = False
        self.enable_starttls = True

        # Verify the server: the SCRAM login runs over this connection, and
        # body encryption doesn't prove who we talk to. The Bosch backend's
        # certificate chains to a public CA (DigiCert QV TLS ICA G1 /
        # QuoVadis Root CA 2 G3, checked 2026-12-18) and matches the host
        # name, so the default trust store suffices; no pinning (a pin would
        # break on every certificate renewal). slixmpp's context is already
        # verifying; set it explicitly so it can't be switched off unnoticed.
        self.ssl_context.check_hostname = True
        self.ssl_context.verify_mode = ssl.CERT_REQUIRED

        self.add_event_handler("session_start", self._on_session_start)
        self.add_event_handler("message", self._on_message)
        self.add_event_handler("failed_auth", self._on_failed_auth)
        self.add_event_handler("disconnected", self._on_disconnected)
        self.add_event_handler("connection_failed", self._on_connection_failed)
        self.add_event_handler("session_bind", self._on_session_bind)

    # -- lifecycle --------------------------------------------------------
    def set_message_callback(self, cb: Callable[[str], None]) -> None:
        self._message_cb = cb

    async def async_connect(self, timeout: float = 30.0) -> None:  # noqa: ASYNC109
        """Connect and wait until the XMPP session is live (or fail)."""
        self._ready.clear()
        self._error = None
        _LOGGER.debug(
            "Connecting to Nefit backend %s:%s as %s",
            self._host,
            self._port,
            self._from,
        )
        # slixmpp 1.15: ClientXMPP.connect(host, port); STARTTLS is applied
        # automatically. Returns a future we don't await — readiness is
        # signalled via the session_start / failed_auth / disconnected events.
        self.connect(self._host, self._port)
        try:
            async with asyncio.timeout(timeout):
                await self._ready.wait()
        except TimeoutError as err:
            _LOGGER.error(
                "Timed out after %ss connecting to %s:%s — no XMPP session. "
                "Check that the Home Assistant host can resolve and reach "
                "%s on port %s (DNS / firewall / network).",
                timeout,
                self._host,
                self._port,
                self._host,
                self._port,
            )
            self._stop()
            raise NefitConnectionError(
                f"Timed out establishing XMPP session to {self._host}:{self._port}"
            ) from err
        if self._error is not None:
            _LOGGER.error("Connection to Nefit backend failed: %s", self._error)
            self._stop()
            raise self._error
        _LOGGER.debug("Nefit XMPP session established")

    @property
    def session_live(self) -> bool:
        """An XMPP session is established and its transport is still open."""
        return self._session_live and self.is_connected()

    def mark_dead(self) -> None:
        """Treat the session as lost, so the next request reconnects."""
        self._session_live = False

    async def async_reconnect(self, timeout: float = 30.0) -> None:  # noqa: ASYNC109
        """Drop whatever is left of the old stream and connect afresh."""
        self._stop()
        await self.async_connect(timeout)

    async def async_disconnect(self) -> None:
        if self._ping_task:
            self._ping_task.cancel()
            self._ping_task = None
        self.cancel_connection_attempt()
        # A close we ask for is not a lost connection: without this the
        # `disconnected` event logs "Lost the XMPP connection" and every
        # unload or restart counted as a drop.
        self._session_live = False
        # Closes an open stream (at most ~2 s), else only fires `disconnected`.
        await self.disconnect()
        # slixmpp starts its outgoing-filter task on connect and never stops
        # it; left pending it outlives the client ("Task was destroyed but it
        # is pending", 16 times after the failed setups of 2026-11-03).
        filters = getattr(self, "_run_out_filters", None)
        if filters is not None and not filters.done():
            filters.cancel()

    async def async_server_alive(
        self,
        timeout: float = _SERVER_PING_TIMEOUT,  # noqa: ASYNC109
    ) -> bool:
        """Whether the Bosch server still answers on this session.

        An XEP-0199 ping to the server. Any reply counts, an error too: a
        server without ping support still proves the stream is alive. Tells a
        silent thermostat (the session is fine) from a dead session, which
        look the same from the request side.
        """
        if not self.session_live:
            return False
        iq = self.Iq()
        iq["type"] = "get"
        iq["to"] = self._host
        iq.xml.append(ET.Element("{urn:xmpp:ping}ping"))
        try:
            await iq.send(timeout=timeout)
        except IqError:
            return True
        except (IqTimeout, NotConnectedError):
            return False
        return True

    def _stop(self) -> None:
        """Cancel a connect still in flight and drop the transport, if any.

        slixmpp's disconnect() and abort() only act on an open transport. A
        connect that has not got one yet keeps running and, when it fails,
        reschedules itself with backoff for ever. Every failed connect and
        every config-entry reload during a backend outage left one of those
        behind; the strays all logged in as the same JID and kicked each
        other off (2026-10-28: 10 drops in 3 s, 48 min unavailable).
        """
        self._session_live = False
        self.cancel_connection_attempt()
        if self.transport:
            self.abort()

    # -- event handlers ---------------------------------------------------
    def _on_session_bind(self, jid: object) -> None:
        _LOGGER.debug("XMPP resource bound: %s", jid)

    async def _on_session_start(self, _event: object) -> None:
        _LOGGER.debug("XMPP session started; sending presence")
        self._session_live = True
        self.send_presence()
        if self._ping_task is None:
            self._ping_task = asyncio.create_task(self._ping_loop())
        self._ready.set()

    def _on_failed_auth(self, event: object) -> None:
        # The SASL condition tells a refused access key from a backend that
        # can't check it right now, which only needs a retry.
        try:
            condition = event["condition"]  # type: ignore[index]
        except (KeyError, TypeError):
            condition = "unknown"
        _LOGGER.warning("Nefit login refused by the backend (%s)", condition)
        if condition in _TRANSIENT_SASL_CONDITIONS:
            self._error = NefitConnectionError(
                f"The Nefit backend can't check the login right now ({condition})"
            )
        else:
            self._error = NefitAccessKeyError(
                "Access key rejected: the Nefit backend refused the login "
                f"({condition})"
            )
        self._ready.set()

    def _on_connection_failed(self, reason: object) -> None:
        _LOGGER.error(
            "TCP/TLS connection to %s:%s failed: %s",
            self._host,
            self._port,
            reason,
        )
        if not self._ready.is_set():
            if self._error is None:
                self._error = NefitConnectionError(
                    f"Could not reach {self._host}:{self._port}: {reason}"
                )
            self._ready.set()

    def _on_disconnected(self, reason: object) -> None:
        # Only meaningful before we are ready; afterwards reconnects are fine.
        if not self._ready.is_set():
            _LOGGER.error(
                "Disconnected from %s before session start: %s",
                self._host,
                reason,
            )
            if self._error is None:
                self._error = NefitConnectionError(
                    f"Disconnected before session start: {reason}"
                )
            self._ready.set()
        elif self._session_live:
            # Not an error yet: the next request reconnects. Logged at WARNING
            # so a flapping connection is visible in the HA log.
            _LOGGER.warning(
                "Lost the XMPP connection to %s (%s); reconnecting on the next request",
                self._host,
                reason,
            )
        self._session_live = False

    def _on_message(self, msg: slixmpp.stanza.Message) -> None:
        if self._message_cb and msg["type"] in ("chat", "normal"):
            body = msg["body"]
            if body:
                self._message_cb(body)

    async def _ping_loop(self) -> None:
        # Keep-alive. Survives a dropped stream (skips while disconnected)
        # instead of dying on the first NotConnectedError.
        try:
            while True:
                await asyncio.sleep(_PING_INTERVAL)
                if not self.session_live:
                    continue
                try:
                    self.send_presence()
                except NotConnectedError:
                    self._session_live = False
        except asyncio.CancelledError:
            pass

    # -- send -------------------------------------------------------------
    def send_body(self, body: str) -> None:
        """Send the HTTP request to the gateway as a raw stanza.

        Built to be byte-identical to the reference (nefit-easy-core):
        ``<message from="..." to="..."><body>...</body></message>`` with
        no ``id``/``type``/``xml:lang`` attributes (slixmpp's helpers add
        those, which the gateway rejects for writes with HTTP 400), and
        every ``\\r`` serialised as the literal ``&#13;\\n`` so the
        gateway's XML parser reconstructs CRLF.

        ``body`` uses ``\\r`` separators (reference style); the CRLF
        transformation happens here.
        """
        escaped = (
            body.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        ).replace("\r", "&#13;\n")
        stanza = (
            f'<message from="{self._from}" to="{self._to}">'
            f"<body>{escaped}</body></message>"
        )
        try:
            self.send_raw(stanza)
        except NotConnectedError as err:
            self._session_live = False
            raise NefitConnectionError(
                "XMPP connection to the Nefit backend is lost"
            ) from err
