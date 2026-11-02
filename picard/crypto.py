"""Encryption layer — AES-256-GCM with Argon2id key derivation.

Every block is encrypted before chunking.  The caller never touches
plaintext after this module returns ciphertext, and never touches
ciphertext after this module returns plaintext.
"""

from __future__ import annotations

import ctypes
import hashlib
import hmac as _hmac_mod
import os
import struct
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


def _zeroize(b: bytearray) -> None:
    """Overwrite a mutable buffer with zeros via libc memset."""
    if b:
        ctypes.memset((ctypes.c_char * len(b)).from_buffer(b), 0, len(b))

# --- Key derivation --------------------------------------------------------

# Argon2id parameters — tuned for interactive use, not archival.
_KDF_TIME_COST = 3
_KDF_MEMORY_COST = 65536  # 64 MiB
_KDF_PARALLELISM = 4
_KDF_HASH_LEN = 32  # 256-bit key
_SALT_LEN = 16


@dataclass(frozen=True, slots=True)
class DerivedKey:
    """A derived 256-bit key plus the salt used to produce it."""

    key: bytes  # 32 bytes
    salt: bytes  # 16 bytes


class DerivedKeyCache:
    """LRU cache for Argon2id-derived keys, keyed by (passphrase_hmac, salt).

    Security hardening:
    - Keys stored as mutable bytearrays and zeroized on eviction/clear.
    - Cache lookup key uses HMAC-SHA256 with a per-boot random secret,
      so passphrase hashes can't be brute-forced from a core dump.
    - Caches AESGCM cipher objects alongside derived keys to avoid
      re-instantiation on every encrypt/decrypt call.
    """

    def __init__(
        self, max_entries: int = 16, ttl_seconds: float = 300.0
    ) -> None:
        self._max = max_entries
        self._ttl = ttl_seconds
        self._store: OrderedDict[
            tuple[bytes, bytes], tuple[bytearray, AESGCM, float]
        ] = OrderedDict()
        self._lock = threading.Lock()
        self._hmac_key = bytearray(os.urandom(32))

    def get(
        self, passphrase: str, salt: bytes
    ) -> tuple[bytes, AESGCM] | None:
        key = (self._hash_pp(passphrase), salt)
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            raw, cipher, expires = entry
            if time.monotonic() > expires:
                _zeroize(raw)
                self._store.pop(key)
                return None
            self._store.move_to_end(key)
            return bytes(raw), cipher

    def put(self, passphrase: str, salt: bytes, raw: bytes) -> AESGCM:
        key = (self._hash_pp(passphrase), salt)
        cipher = AESGCM(raw)
        stored = bytearray(raw)
        with self._lock:
            old = self._store.pop(key, None)
            if old is not None:
                _zeroize(old[0])
            while len(self._store) >= self._max:
                _, evicted = self._store.popitem(last=False)
                _zeroize(evicted[0])
            self._store[key] = (stored, cipher, time.monotonic() + self._ttl)
        return cipher

    def clear(self) -> None:
        with self._lock:
            for raw, _cipher, _exp in self._store.values():
                _zeroize(raw)
            self._store.clear()

    def close(self) -> None:
        """Zeroize all cached keys and the HMAC secret."""
        self.clear()
        _zeroize(self._hmac_key)

    def _hash_pp(self, passphrase: str) -> bytes:
        return _hmac_mod.new(
            self._hmac_key, passphrase.encode("utf-8"), hashlib.sha256
        ).digest()


_key_cache: DerivedKeyCache | None = None


def set_key_cache(cache: DerivedKeyCache | None) -> None:
    """Install a module-level DerivedKeyCache (or None to disable)."""
    global _key_cache
    _key_cache = cache


def derive_key(
    passphrase: str, salt: bytes | None = None
) -> tuple[DerivedKey, AESGCM]:
    """Derive a 256-bit key from *passphrase* via Argon2id.

    Returns (DerivedKey, AESGCM) — the cipher object is cached alongside
    the key material so callers don't recreate it per call.

    If *salt* is ``None`` a fresh random salt is generated.  To re-derive
    the same key later (for decryption) pass the original salt back in.
    """
    if salt is None:
        salt = os.urandom(_SALT_LEN)
    if len(salt) != _SALT_LEN:
        raise ValueError(f"salt must be {_SALT_LEN} bytes, got {len(salt)}")

    if _key_cache is not None:
        cached = _key_cache.get(passphrase, salt)
        if cached is not None:
            raw, cipher = cached
            return DerivedKey(key=raw, salt=salt), cipher

    raw = hash_secret_raw(
        secret=passphrase.encode("utf-8"),
        salt=salt,
        time_cost=_KDF_TIME_COST,
        memory_cost=_KDF_MEMORY_COST,
        parallelism=_KDF_PARALLELISM,
        hash_len=_KDF_HASH_LEN,
        type=Type.ID,
    )

    if _key_cache is not None:
        cipher = _key_cache.put(passphrase, salt, raw)
    else:
        cipher = AESGCM(raw)

    return DerivedKey(key=raw, salt=salt), cipher


# --- Per-file keys -----------------------------------------------------------


@dataclass(frozen=True, slots=True)
class FileKey:
    """A cipher for one file: a single Argon2id derivation reused for every block."""

    salt: bytes
    cipher: AESGCM


def new_file_key(passphrase: str) -> FileKey:
    """Derive a fresh per-file key (one Argon2id run, random salt). CPU heavy."""
    dk, cipher = derive_key(passphrase)
    return FileKey(salt=dk.salt, cipher=cipher)


class KeyMemo:
    """Per-operation memo of derived ciphers, safe to share across threads.

    Reading a file with many blocks that share one salt would otherwise run
    Argon2id once per block, or once per concurrent worker before the first
    result lands. The memo derives each salt exactly once and lets the other
    callers wait for it. Drop the object when the operation ends.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._ciphers: dict[bytes, AESGCM] = {}
        self._salt_locks: dict[bytes, threading.Lock] = {}

    def cipher_for(self, passphrase: str, salt: bytes) -> AESGCM:
        with self._lock:
            cipher = self._ciphers.get(salt)
            if cipher is not None:
                return cipher
            salt_lock = self._salt_locks.setdefault(salt, threading.Lock())
        with salt_lock:
            with self._lock:
                cipher = self._ciphers.get(salt)
            if cipher is not None:
                return cipher
            _dk, cipher = derive_key(passphrase, salt=salt)
            with self._lock:
                self._ciphers[salt] = cipher
            return cipher


def _block_aad(block_index: int) -> bytes:
    return _AAD_V3 + struct.pack("!Q", block_index)


# --- Authenticated encryption -----------------------------------------------

_NONCE_LEN = 12  # 96-bit nonce for AES-GCM

# Format v2 wire layout:
#   [version 1B][alg 1B][salt 16B][nonce 12B][ciphertext+GCM_tag]
_FORMAT_V2 = 2
_ALG_AES256GCM = 0x01
_KNOWN_ALGS = frozenset({_ALG_AES256GCM})

_HEADER_V2 = struct.Struct(f"!BB{_SALT_LEN}s{_NONCE_LEN}s")  # 30 bytes

# Format v3 (per-file key) uses the same 30-byte header with version 3:
#   [3 1B][alg 1B][file salt 16B][nonce 12B][ciphertext+GCM_tag]
# The key comes from ONE Argon2id run per file (the salt is shared by all of
# its blocks), and the block index is authenticated as associated data so
# blocks cannot be reordered or moved between positions. The manifest id is
# deliberately not part of the AAD: cp and rollback share ciphertext between
# manifests.
_FORMAT_V3 = 3
_AAD_V3 = b"picard-block-v3:"

# Legacy format (pre-v2): [salt 16B][nonce 12B][ciphertext+GCM_tag]
_HEADER_LEGACY = struct.Struct(f"!{_SALT_LEN}s{_NONCE_LEN}s")  # 28 bytes


def encrypt(
    plaintext: bytes,
    passphrase: str,
    *,
    file_key: FileKey | None = None,
    block_index: int | None = None,
) -> bytes:
    """Encrypt *plaintext* under *passphrase*.

    Without *file_key* this derives a fresh key (Argon2id) and returns a v2
    blob. With *file_key* (and the block's index) it reuses that key and
    returns a v3 blob, which costs microseconds instead of ~85 ms.
    """
    if file_key is not None:
        if block_index is None or block_index < 0:
            raise ValueError("block_index is required with a file_key")
        nonce = os.urandom(_NONCE_LEN)
        ct = file_key.cipher.encrypt(nonce, plaintext, _block_aad(block_index))
        return _HEADER_V2.pack(_FORMAT_V3, _ALG_AES256GCM, file_key.salt, nonce) + ct
    dk, cipher = derive_key(passphrase)
    nonce = os.urandom(_NONCE_LEN)
    ct = cipher.encrypt(nonce, plaintext, associated_data=None)
    return _HEADER_V2.pack(_FORMAT_V2, _ALG_AES256GCM, dk.salt, nonce) + ct


def _decrypt_v2(blob: bytes, passphrase: str) -> bytes:
    if len(blob) < _HEADER_V2.size:
        raise ValueError("blob too short to contain v2 header")
    _ver, alg, salt, nonce = _HEADER_V2.unpack_from(blob)
    if alg not in _KNOWN_ALGS:
        raise ValueError(f"unsupported algorithm: 0x{alg:02x}")
    ct = blob[_HEADER_V2.size:]
    dk, cipher = derive_key(passphrase, salt=salt)
    return cipher.decrypt(nonce, ct, associated_data=None)


def _decrypt_legacy(blob: bytes, passphrase: str) -> bytes:
    if len(blob) < _HEADER_LEGACY.size:
        raise ValueError("blob too short to contain header")
    salt, nonce = _HEADER_LEGACY.unpack_from(blob)
    ct = blob[_HEADER_LEGACY.size:]
    dk, cipher = derive_key(passphrase, salt=salt)
    return cipher.decrypt(nonce, ct, associated_data=None)


def _decrypt_v3(
    blob: bytes, passphrase: str, block_index: int, memo: KeyMemo | None,
) -> bytes:
    _ver, _alg, salt, nonce = _HEADER_V2.unpack_from(blob)
    if memo is not None:
        cipher = memo.cipher_for(passphrase, salt)
    else:
        _dk, cipher = derive_key(passphrase, salt=salt)
    return cipher.decrypt(nonce, blob[_HEADER_V2.size:], _block_aad(block_index))


def decrypt(
    blob: bytes,
    passphrase: str,
    *,
    block_index: int | None = None,
    memo: KeyMemo | None = None,
) -> bytes:
    """Decrypt a blob produced by :func:`encrypt`.

    Handles v3 (per-file key, needs *block_index*), v2 (version+alg header)
    and legacy (salt+nonce) formats. Pass a shared *memo* when decrypting
    many blocks of one file so the key is derived once.
    """
    if len(blob) < _HEADER_LEGACY.size:
        raise ValueError("blob too short to contain header")
    looks_v3 = (
        len(blob) >= _HEADER_V2.size
        and blob[0] == _FORMAT_V3
        and blob[1] in _KNOWN_ALGS
    )
    if looks_v3 and block_index is not None:
        try:
            return _decrypt_v3(blob, passphrase, block_index, memo)
        except InvalidTag:
            # 1/65536 chance a legacy blob's salt starts with 0x03 0x01.
            return _decrypt_legacy(blob, passphrase)
    if len(blob) >= _HEADER_V2.size and blob[0] == _FORMAT_V2:
        if blob[1] not in _KNOWN_ALGS:
            raise ValueError(f"unsupported algorithm: 0x{blob[1]:02x}")
        try:
            return _decrypt_v2(blob, passphrase)
        except InvalidTag:
            # 1/65536 chance a legacy blob's salt starts with 0x02 0x01;
            # GCM auth fails on v2 parse, fall back to legacy format.
            return _decrypt_legacy(blob, passphrase)
    try:
        return _decrypt_legacy(blob, passphrase)
    except InvalidTag:
        if looks_v3 and block_index is None:
            raise ValueError(
                "this looks like a v3 (per-file key) block; pass block_index"
            ) from None
        raise
