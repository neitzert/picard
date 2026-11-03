"""Key hierarchy — master key loading and per-adapter sub-key derivation.

One master key (from passphrase or keyfile) derives deterministic
sub-keys for each adapter. Sub-keys are rotatable by version number.
Compromising one adapter's sub-key reveals nothing about others.
"""

from __future__ import annotations

import base64
import ctypes
import hashlib
import hmac
import os
from dataclasses import dataclass
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from picard.crypto import derive_key

_SALT_LEN = 16


@dataclass(frozen=True, slots=True)
class MasterKey:
    key: bytes
    salt: bytes
    source: str


@dataclass(frozen=True, slots=True)
class SubKey:
    key: bytes
    adapter_name: str
    version: int


def load_master_key(
    passphrase: str | None = None,
    keyfile: Path | None = None,
    salt: bytes | None = None,
) -> MasterKey:
    if passphrase and keyfile:
        raise ValueError("provide passphrase or keyfile, not both")
    if not passphrase and not keyfile:
        raise ValueError("provide passphrase or keyfile")

    if keyfile:
        raw = bytearray(Path(keyfile).read_bytes())
        if salt is None:
            salt = os.urandom(_SALT_LEN)
        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            info=b"picard-keyfile-v1",
        )
        try:
            key = hkdf.derive(bytes(raw))
        finally:
            ctypes.memset((ctypes.c_char * len(raw)).from_buffer(raw), 0, len(raw))
        return MasterKey(key=key, salt=salt, source="keyfile")

    dk, _cipher = derive_key(passphrase, salt=salt)
    return MasterKey(key=dk.key, salt=dk.salt, source="passphrase")


def derive_sub_key(master: MasterKey, adapter_name: str, version: int = 1) -> SubKey:
    info = f"picard-{adapter_name}-v{version}".encode()
    hkdf = HKDF(algorithm=hashes.SHA256(), length=32, salt=master.salt, info=info)
    sub_key_bytes = hkdf.derive(master.key)
    return SubKey(key=sub_key_bytes, adapter_name=adapter_name, version=version)


def derive_correlation_tag(sub_key: SubKey, manifest_id: str) -> bytes:
    return hmac.new(sub_key.key, manifest_id.encode(), hashlib.sha256).digest()[:8]


def export_master_key_salt(master: MasterKey) -> dict:
    """Export the non-secret parts needed to re-derive on another machine."""
    return {"salt": base64.b64encode(master.salt).decode(), "source": master.source}


def import_master_key(
    portable: dict,
    passphrase: str | None = None,
    keyfile: Path | None = None,
) -> MasterKey:
    """Re-derive a MasterKey on another machine using exported salt."""
    salt = base64.b64decode(portable["salt"])
    return load_master_key(passphrase=passphrase, keyfile=keyfile, salt=salt)


class KeyRing:
    def __init__(self, master: MasterKey) -> None:
        self._master = master
        # kept so callers (bundle export) can reuse the exact master the store was sealed with
        self._cache: dict[tuple[str, int], SubKey] = {}
        self.versions: dict[str, int] = {}

    def get_sub_key(self, adapter_name: str, version: int = 1) -> SubKey:
        cache_key = (adapter_name, version)
        if cache_key not in self._cache:
            self._cache[cache_key] = derive_sub_key(self._master, adapter_name, version)
        return self._cache[cache_key]

    @property
    def master(self) -> MasterKey:
        return self._master

    def current_version(self, adapter_name: str) -> int:
        return self.versions.get(adapter_name, 1)

    def current_sub_key(self, adapter_name: str) -> SubKey:
        """The sub-key new data for *adapter_name* should be sealed with."""
        return self.get_sub_key(adapter_name, self.current_version(adapter_name))

    def rotate(self, adapter_name: str) -> SubKey:
        current = self.versions.get(adapter_name, 1)
        new_version = current + 1
        self.versions[adapter_name] = new_version
        return self.get_sub_key(adapter_name, new_version)


def _key_check(master: MasterKey) -> bytes:
    return hmac.new(master.key, b"picard-master-key-check-v1", hashlib.sha256).digest()


def open_key_ring(
    index,
    passphrase: str | None = None,
    keyfile: Path | None = None,
) -> KeyRing:
    """The store's KeyRing, with a master key that is the same in every process.

    A master key made from a passphrase needs a salt, and load_master_key picks a random one
    when none is given, so each run used to get a different key and could not read what an
    earlier run had sealed. The salt is kept in the index: the first call stores it, later
    calls reuse it. A check value stored with it turns a wrong passphrase or key file into a
    clear error here instead of an InvalidTag deep inside a read.
    """
    record = index.get_master_key_record()
    master = load_master_key(
        passphrase=passphrase, keyfile=keyfile, salt=record[0] if record else None,
    )
    if record is None:
        index.init_master_key_record(master.salt, master.source, _key_check(master))
        return KeyRing(master)
    salt, source, check = record
    if source != master.source:
        raise ValueError(
            f"this store's chunks were sealed with a {source}; "
            f"give a {source} (not a {master.source})"
        )
    if not hmac.compare_digest(check, _key_check(master)):
        raise ValueError(f"wrong {source} for this store")
    return KeyRing(master)


class SealedStoreError(RuntimeError):
    """The store holds sealed chunks but no passphrase or key file was given to open them."""


def ring_for_store(
    index,
    index_path=None,
    *,
    passphrase: str | None = None,
    keyfile: Path | None = None,
):
    """What an unattended entry point (dashboard, MCP, WebDAV) needs to use a store.

    Returns ``(key_ring, data_passphrase)``. The passphrase comes from the argument, then
    ``PICARD_PASSPHRASE``, then the system keyring (see :mod:`picard.passphrase`).

    A store becomes *sealed* the first time the CLI writes to it (it always has a passphrase).
    Once it is, every entry point must open it the same way or it cannot read or write
    consistently, so a missing passphrase is an error here, not a silent downgrade. A store
    that was never sealed stays unsealed; the key ring is None and reads and writes work as before.
    """
    from picard.passphrase import get_passphrase

    pp = passphrase or get_passphrase(index_path)
    if index.get_master_key_record() is None:
        return None, pp
    if keyfile:
        return open_key_ring(index, keyfile=keyfile), pp
    if not pp:
        raise SealedStoreError(
            "this store holds sealed chunks and needs its passphrase to open them. "
            "Store it in the system keyring with `picard keyring set`, or set PICARD_PASSPHRASE."
        )
    return open_key_ring(index, passphrase=pp), pp
