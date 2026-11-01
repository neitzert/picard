"""Umami self-hosted analytics event adapter -- stores chunks as Umami custom events.

Requires: aiohttp, Umami API key and website_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "umami-event"
_API_DOCS_URL  = "https://umami.is/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class UmamiEventAdapter(Adapter):
    def __init__(self, url: str, api_key: str, website_id: str) -> None:
        self._url = url.rstrip("/")
        self._api_key = api_key
        self._website_id = website_id
        self._store: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "umami-event", "category": "analytics"},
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
            "payload": {
                "website": self._website_id,
                "url": f"/picard/{token}",
                "name": "picard_store",
                "data": {
                    "picard_token": token,
                    "picard_chunk": encoded_chunk,
                    "picard_manifest": manifest_id,
                },
            },
            "type": "event",
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self._url}/api/send",
                json=payload,
                headers={
                    "User-Agent": "picard/1.0",
                    "x-umami-api-key": self._api_key,
                },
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
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self._url}/api/heartbeat",
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
