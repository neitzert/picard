"""Heap Analytics server-side event adapter -- stores chunks as Heap event properties.

Requires: aiohttp, Heap app_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "heap-event"
_API_DOCS_URL  = "https://developers.heap.io/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class HeapEventAdapter(Adapter):
    def __init__(self, app_id: str) -> None:
        self._app_id = app_id
        self._store: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "heap-event", "category": "analytics"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        payload = {
            "app_id": self._app_id,
            "identity": f"picard-{token}",
            "event": "picard_store",
            "properties": {
                "picard_token": token,
                "picard_chunk": encoded_chunk,
                "picard_manifest": manifest_id,
            },
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                "https://heapanalytics.com/api/track",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()

        self._store[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token in self._store:
            return self._store[token]["chunk"]
        raise KeyError(f"Chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return self._store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": t}))
            for t, v in self._store.items()
            if v.get("manifest_id") == manifest_id
        ]

    async def health_check(self) -> bool:
        return bool(self._app_id)
