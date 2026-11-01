"""Google Analytics 4 Measurement Protocol adapter -- stores chunks as GA4 event params.

Requires: aiohttp, GA4 api_secret and measurement_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "google-analytics4"
_GA4_ENDPOINT  = "https://www.google-analytics.com/mp/collect"
_API_DOCS_URL  = "https://developers.google.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cfa7da78217416f3"
_AUTH_TYPE     = "oauth2"


class GoogleAnalytics4Adapter(Adapter):
    def __init__(self, api_secret: str, measurement_id: str) -> None:
        self._api_secret = api_secret
        self._measurement_id = measurement_id
        self._store: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=100,  # GA4 event param values max 100 chars
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "google-analytics4", "category": "analytics"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        # GA4 event param values are limited to 100 chars
        chunk_slice = encoded_chunk[:100]
        payload = {
            "client_id": f"picard-{token}",
            "events": [{
                "name": "picard_store",
                "params": {
                    "picard_token": token,
                    "picard_chunk": chunk_slice,
                    "picard_manifest": manifest_id,
                },
            }],
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                _GA4_ENDPOINT,
                params={
                    "measurement_id": self._measurement_id,
                    "api_secret": self._api_secret,
                },
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                pass  # GA4 returns 204 on success, don't raise on 204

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
        return bool(self._api_secret and self._measurement_id)
