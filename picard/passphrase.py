"""Where the data passphrase comes from: the environment, then the system keyring.

The CLI prompts for it, but the dashboard, the MCP server and WebDAV run unattended and cannot.
They used to read ``PICARD_PASSPHRASE`` only, which means putting a secret in an environment
block or a service definition. The system keyring (Windows Credential Manager, macOS Keychain,
Secret Service) is the better home: ``picard keyring set`` stores it once and every entry point,
CLI included, finds it.

Lookup order: ``PICARD_PASSPHRASE``, the entry for this store, the ``default`` entry. Entries are
keyed by the index file, so two stores can have different passphrases.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

SERVICE = "picard"
ENV_VAR = "PICARD_PASSPHRASE"
_DEFAULT_ENTRY = "default"


class KeyringUnavailable(RuntimeError):
    """No usable system keyring on this machine."""


def store_id(index_path: str | os.PathLike) -> str:
    """Stable keyring username for the store whose index lives at *index_path*."""
    resolved = os.path.normcase(os.path.abspath(os.path.expanduser(str(index_path))))
    return "store-" + hashlib.sha256(resolved.encode("utf-8")).hexdigest()[:16]


def _backend():
    """The keyring backend, or None when the module is missing or only a stub backend exists."""
    try:
        import keyring
    except ImportError:
        return None
    try:
        backend = keyring.get_keyring()
        if getattr(backend, "priority", 0) <= 0:
            return None
    except Exception:
        return None
    return keyring


def keyring_available() -> bool:
    return _backend() is not None


def _entries(index_path) -> list[str]:
    names = [store_id(index_path)] if index_path else []
    return names + [_DEFAULT_ENTRY]


def get_passphrase(index_path: str | os.PathLike | None = None) -> str | None:
    """The passphrase for the store at *index_path*, or None if none is stored anywhere."""
    from_env = os.environ.get(ENV_VAR)
    if from_env:
        return from_env
    kr = _backend()
    if kr is None:
        return None
    for name in _entries(index_path):
        try:
            value = kr.get_password(SERVICE, name)
        except Exception:
            value = None
        if value:
            return value
    return None


def passphrase_source(index_path: str | os.PathLike | None = None) -> str | None:
    """Where :func:`get_passphrase` would find the passphrase, without revealing it."""
    if os.environ.get(ENV_VAR):
        return "environment (PICARD_PASSPHRASE)"
    kr = _backend()
    if kr is None:
        return None
    entries = _entries(index_path)
    for name in entries:
        try:
            if kr.get_password(SERVICE, name):
                return "system keyring (default entry)" if name == _DEFAULT_ENTRY else "system keyring (this store)"
        except Exception:
            continue
    return None


def set_passphrase(passphrase: str, index_path: str | os.PathLike | None = None, *, default: bool = False) -> str:
    """Store *passphrase* for one store (or as the default for all). Returns the entry name."""
    if not passphrase:
        raise ValueError("passphrase must not be empty")
    kr = _backend()
    if kr is None:
        raise KeyringUnavailable(
            "no system keyring available; install the 'keyring' package or set PICARD_PASSPHRASE"
        )
    if default or index_path is None:
        name = _DEFAULT_ENTRY
    else:
        name = store_id(index_path)
    kr.set_password(SERVICE, name, passphrase)
    return name


def clear_passphrase(index_path: str | os.PathLike | None = None, *, default: bool = False) -> bool:
    """Remove the stored passphrase. Returns False if there was none."""
    kr = _backend()
    if kr is None:
        raise KeyringUnavailable("no system keyring available")
    name = _DEFAULT_ENTRY if (default or index_path is None) else store_id(index_path)
    try:
        if not kr.get_password(SERVICE, name):
            return False
        kr.delete_password(SERVICE, name)
    except Exception:
        return False
    return True
