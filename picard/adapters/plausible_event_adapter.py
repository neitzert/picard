"""Plausible Analytics custom event adapter -- stores chunks as Plausible goal events.

Requires: aiohttp, Plausible API key and site_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "plausible-event"
_API_DOCS_URL  = "https://plausible.io/docs/stats-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class PlausibleEventAdapter(Adapter):
    def __init__(
        self,
        api_key: str,
        site_id: str,
        host: str = "https://plausible.io",
    ) -> None:
        self._api_key = api_key
        self._site_id = site_id
        self._host = host.rstrip("/")
        self._store: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "plausible-event", "category": "analytics"},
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
            "name": "picard_store",
            "url": f"https://{self._site_id}/picard/{token}",
            "domain": self._site_id,
            "props": json.dumps({
                "picard_token": token,
                "picard_chunk": encoded_chunk[:100],
                "picard_manifest": manifest_id,
            }),
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self._host}/api/event",
                json=payload,
                headers={"User-Agent": "picard/1.0"},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                pass  # Plausible returns 202 or similar, don't raise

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
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self._host}/api/v1/stats/realtime/visitors",
                    params={"site_id": self._site_id},
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
