"""Sealed envelope — encrypted chunk wire format.

Replaces the plaintext PCHK header with an opaque binary blob
indistinguishable from random data. Only the correlation tag
is visible for grouping.

Wire format v1 (sub-key version 1):
    [1 1B][correlation_tag 8B][nonce 12B][ciphertext+GCM_tag...]

Wire format v2 (any later sub-key version, after a key rotation):
    [2 1B][key_version 2B][correlation_tag 8B][nonce 12B][ciphertext+GCM_tag...]

The ciphertext contains the original PCHK-encoded chunk, encrypted
with the adapter's sub-key. Overhead: 37 bytes (v1) or 39 bytes (v2). The envelope
names the key version that sealed it, so chunks written before a rotation stay
readable afterwards.
"""

from __future__ import annotations

import os
import re
import struct
import threading

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from picard.keys import SubKey, derive_correlation_tag

_VERSION = 1
_VERSION_KEYED = 2
_NONCE_LEN = 12
ENVELOPE_OVERHEAD = 1 + 8 + _NONCE_LEN + 16  # 37 bytes (v1)
ENVELOPE_OVERHEAD_KEYED = ENVELOPE_OVERHEAD + 2  # 39 bytes (v2)
MAX_ENVELOPE_OVERHEAD = ENVELOPE_OVERHEAD_KEYED
MAX_KEY_VERSION = 0xFFFF

_cipher_cache: dict[bytes, AESGCM] = {}
_cipher_lock = threading.Lock()
_CIPHER_CACHE_MAX = 64


def _get_cipher(key: bytes) -> AESGCM:
    with _cipher_lock:
        cipher = _cipher_cache.get(key)
        if cipher is not None:
            return cipher
    cipher = AESGCM(key)
    with _cipher_lock:
        if len(_cipher_cache) >= _CIPHER_CACHE_MAX:
            _cipher_cache.pop(next(iter(_cipher_cache)))
        _cipher_cache[key] = cipher
    return cipher


def seal(encoded_chunk: str, sub_key: SubKey, manifest_id: str) -> bytes:
    correlation_tag = derive_correlation_tag(sub_key, manifest_id)
    nonce = os.urandom(_NONCE_LEN)
    ciphertext = _get_cipher(sub_key.key).encrypt(
        nonce, encoded_chunk.encode(), associated_data=correlation_tag
    )
    if sub_key.version == 1:
        return bytes([_VERSION]) + correlation_tag + nonce + ciphertext
    if not 1 <= sub_key.version <= MAX_KEY_VERSION:
        raise ValueError(f"key version out of range: {sub_key.version}")
    return (
        bytes([_VERSION_KEYED]) + struct.pack("!H", sub_key.version)
        + correlation_tag + nonce + ciphertext
    )


def _parse(envelope: bytes) -> tuple[int, bytes, bytes, bytes]:
    """Return (key_version, correlation_tag, nonce, ciphertext)."""
    if len(envelope) < ENVELOPE_OVERHEAD:
        raise ValueError("envelope too short")
    version = envelope[0]
    if version == _VERSION:
        return 1, envelope[1:9], envelope[9:21], envelope[21:]
    if version == _VERSION_KEYED:
        if len(envelope) < ENVELOPE_OVERHEAD_KEYED:
            raise ValueError("envelope too short")
        (key_version,) = struct.unpack("!H", envelope[1:3])
        return key_version, envelope[3:11], envelope[11:23], envelope[23:]
    raise ValueError(f"unsupported envelope version: {version}")


def envelope_key_version(envelope: bytes) -> int:
    """The sub-key version that sealed *envelope* (1 for the original format)."""
    return _parse(envelope)[0]


def unseal(envelope: bytes, sub_key: SubKey) -> str:
    key_version, correlation_tag, nonce, ciphertext = _parse(envelope)
    if key_version != sub_key.version:
        raise ValueError(
            f"envelope was sealed under key version {key_version}, "
            f"not {sub_key.version}"
        )
    plaintext = _get_cipher(sub_key.key).decrypt(
        nonce, ciphertext, associated_data=correlation_tag
    )
    return plaintext.decode()


_TAG_IN_GROUP = re.compile(r"^__t([0-9a-f]{16})_")
_TAG_PREFIX = re.compile(r"^T([0-9a-f]{16}):")


def wire_tag(wire: str) -> str | None:
    """The correlation tag (16 hex characters) a stored string carries, or None.

    Three shapes carry one: a sealed envelope (hex, tag inside), a RAID piece wrapped in a chunk
    whose manifest id starts ``__t<tag>_``, and an erasure shard prefixed ``T<tag>:``. The RAID
    pool adds the last two so that its pieces, which are not envelopes, can still be found by tag.
    """
    if wire.startswith("PCHK:"):
        m = _TAG_IN_GROUP.match(wire[5:].split(":", 2)[1] if wire.count(":") >= 2 else "")
        return m.group(1) if m else None
    m = _TAG_PREFIX.match(wire)
    if m:
        return m.group(1)
    try:
        return extract_correlation_tag(bytes.fromhex(wire)).hex()
    except ValueError:
        return None


def extract_correlation_tag(envelope: bytes) -> bytes:
    if len(envelope) < 9:
        raise ValueError("envelope too short for correlation tag")
    if envelope[0] == _VERSION_KEYED:
        if len(envelope) < 11:
            raise ValueError("envelope too short for correlation tag")
        return envelope[3:11]
    return envelope[1:9]
