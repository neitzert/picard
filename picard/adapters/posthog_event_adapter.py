"""PostHog event adapter -- stores chunks as PostHog custom event properties.

Requires: aiohttp, PostHog API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "posthog-event"
_API_DOCS_URL  = "https://posthog.com/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:093d475d5cb61c25"
_AUTH_TYPE     = "api-key"


class PosthogEventAdapter(Adapter):
    def __init__(
        self,
        api_key: str,
        host: str = "https://app.posthog.com",
    ) -> None:
        self._api_key = api_key
        self._host = host.rstrip("/")
        self._store: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "posthog-event", "category": "analytics"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        distinct_id = f"picard-{token}"
        payload = {
            "api_key": self._api_key,
            "event": "picard_store",
            "distinct_id": distinct_id,
            "properties": {
                "picard_token": token,
                "picard_chunk": encoded_chunk,
                "picard_manifest": "",
            },
        }
        # Decode manifest_id from chunk
        try:
            from picard.chunker import Chunk
            c = Chunk.decode(encoded_chunk)
            payload["properties"]["picard_manifest"] = c.manifest_id
        except Exception:
            pass

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self._host}/capture/",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()

        self._store[token] = {
            "chunk": encoded_chunk,
            "distinct_id": distinct_id,
            "manifest_id": payload["properties"]["picard_manifest"],
        }
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._store:
            return self._store[token]["chunk"]
        raise KeyError(f"Chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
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
                    f"{self._host}/api/projects/",
                    headers={"Authorization": f"Bearer {self._api_key}"},
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
