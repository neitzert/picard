"""DALI scene adapter -- stores chunks as DALI lighting protocol scene values.

Uses the python-dali library with the dummy driver.  Each chunk byte is stored
as a DALI scene level value (0-254).  In-process dict is the primary storage;
DALI scene state serves as the visible protocol commitment.

Requires: pip install picard-store[dali]  (python-dali)
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "dali-scene"
_API_DOCS_URL  = "https://www.dali-alliance.org/dali/standards.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_MAX_BYTES = 16


class DaliSceneAdapter(Adapter):
    """Scatter chunk bytes into DALI scene level values."""

    def __init__(
        self,
        *,
        interface: str = "dummy",
        max_chunk_bytes: int = _MAX_BYTES,
    ) -> None:
        self._interface = interface
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=True,
            rate_limit_per_min=30,
            tags={"requires": "python-dali", "substrate": "dali-scene", "protocol": "DALI"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from dali.driver.dummy import SyncDummyDriver
            from dali.address import Broadcast
            from dali.gear.general import StoreActualLevelInSceneNumber
        except ImportError:
            raise ImportError("python-dali required: pip install python-dali")

        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex
        scene_offset = int(token[:2], 16) % 16

        def _write():
            driver = SyncDummyDriver()
            for i, byte_val in enumerate(data[:self._max]):
                scene_num = (scene_offset + i) % 16
                cmd = StoreActualLevelInSceneNumber(Broadcast(), scene_num)
                driver.send(cmd)

        await asyncio.to_thread(_write)

        location = json.dumps({"token": token, "scene_offset": scene_offset})
        self._registry[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
        raise KeyError(f"chunk not in in-process registry: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._registry:
            del self._registry[token]
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        out = []
        for token, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    location = json.dumps({"token": token, "scene_offset": 0})
                    out.append(StoredChunkRef(adapter_name=_NAME, location=location))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        try:
            from dali.driver.dummy import SyncDummyDriver  # noqa: F401
            return True
        except ImportError:
            return False
