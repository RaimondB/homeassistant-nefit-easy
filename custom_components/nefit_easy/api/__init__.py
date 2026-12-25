"""Native Nefit/Bosch Easy protocol client (XMPP + AES, no external lib)."""

from __future__ import annotations

from .client import NefitClient, async_create_client, reset_backoff
from .errors import (
    NefitAccessKeyError,
    NefitAuthError,
    NefitConnectionError,
    NefitError,
    NefitPasswordError,
    NefitTimeoutError,
)

__all__ = [
    "NefitAccessKeyError",
    "NefitAuthError",
    "NefitClient",
    "NefitConnectionError",
    "NefitError",
    "NefitPasswordError",
    "NefitTimeoutError",
    "async_create_client",
    "reset_backoff",
]
