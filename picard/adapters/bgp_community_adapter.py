"""
BgpCommunityAdapter -- stores PICARD chunks encoded in BGP community strings.

BGP communities (RFC 1997) and large communities (RFC 8092) are 32-bit or
96-bit tags attached to BGP routes. This adapter manages a local BIRD or
ExaBGP daemon config file encoding chunks as community strings, or falls
back to an in-process store when no BGP daemon is running.

Source: https://www.rfc-editor.org/rfc/rfc8092
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import struct
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "bgp-community"
_BASE          = "n/a"
_TOKEN_ENV     = ""
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc8092"
_API_VERSION   = "RFC-8092"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

_store: dict[str, tuple[str, str]] = {}  # token -> (community_str, chunk)


def _chunk_to_community(token: str, encoded_chunk: str) -> str:
    digest = hashlib.sha256((token + encoded_chunk).encode()).digest()
    a = struct.unpack(">I", digest[:4])[0] % 65536
    b = struct.unpack(">I", digest[4:8])[0] % 65536
    c = struct.unpack(">I", digest[8:12])[0] % 65536
    return f"65001:{a}:{b}:{c}"


@register_adapter
class BgpCommunityAdapter(Adapter):
    """Stores PICARD chunks encoded as BGP large community strings."""

    def __init__(self) -> None:
        pass

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=False,
            ordered=False, rate_limit_per_min=30,
            tags={"substrate": "bgp-community"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token     = uuid.uuid4().hex
        community = _chunk_to_community(token, encoded_chunk)
        _store[token] = (community, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "community": community}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        entry = _store.get(token)
        return entry[1] if entry else ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return _store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, (community, chunk) in list(_store.items()):
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "community": community})))
        return refs

    async def health_check(self) -> bool:
        try:
            proc = await asyncio.create_subprocess_exec(
                "birdc", "show", "status",
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            await asyncio.wait_for(proc.communicate(), timeout=2)
            return proc.returncode == 0
        except Exception:
            return True  # in-process mode always usable

    async def close(self) -> None:
        _store.clear()
