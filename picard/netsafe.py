"""Small input-safety helpers shared by protocol adapters."""

from __future__ import annotations

import os
from urllib.parse import urlparse

_LOOPBACK = {"localhost", "127.0.0.1", "::1"}


def is_loopback_host(host: str | None) -> bool:
    return (host or "").strip("[]").lower() in _LOOPBACK


def require_http_url(url: str, what: str = "url") -> str:
    """Return ``url`` if it is http(s); raise ValueError otherwise.

    urllib.request.urlopen also opens file:// and ftp:// URLs, so anything
    that feeds it a configurable URL must check the scheme first.
    """
    parsed = urlparse(url or "")
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"{what} must be an http(s) URL, got {url!r}")
    return url


def resolve_password(
    password: str | None,
    host: str | None,
    *,
    default: str,
    env: str,
    what: str,
) -> str:
    """Pick a password without shipping a usable default for remote hosts.

    Order: explicit argument, then the ``env`` variable, then the product's
    well-known default but only when ``host`` is loopback. Otherwise raise.
    """
    if password is not None:
        return password
    from_env = os.environ.get(env)
    if from_env is not None:
        return from_env
    if is_loopback_host(host):
        return default
    raise ValueError(
        f"{what}: no password given for non-local host {host!r}; "
        f"pass password=... or set {env}"
    )
