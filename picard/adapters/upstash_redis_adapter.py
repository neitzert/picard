"""Upstash Redis adapter -- stores chunks in Upstash serverless Redis via REST.

Each chunk becomes a Redis string key under ``picard:{manifest_id}:{block}:{chunk}``.

Requires: pip install httpx
Environment: UPSTASH_REDIS_REST_URL, UPSTASH_REDIS_REST_TOKEN
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "upstash-redis"
_API_DOCS_URL  = "https://upstash.com/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ae06f00f0850745d"
_AUTH_TYPE     = "none"


class UpstashRedisAdapter(Adapter):
    """Scatter chunks into Upstash serverless Redis."""

    def __init__(
        self,
        rest_url: str | None = None,
        rest_token: str | None = None,
        *,
        prefix: str = "picard",
        ttl_seconds: int | None = None,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._url = (rest_url or os.environ.get("UPSTASH_REDIS_REST_URL", "")).rstrip("/")
        self._token = rest_token or os.environ.get("UPSTASH_REDIS_REST_TOKEN", "")
        self._prefix = prefix
        self._ttl = ttl_seconds
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        if self._session is not None:
            return self._session
        import httpx

        self._session = httpx.AsyncClient(
            headers={"Authorization": f"Bearer {self._token}"}
        )
        return self._session

    async def _cmd(self, *args) -> object:
        session = await self._get_session()
        resp = await session.post(self._url, json=list(args))
        resp.raise_for_status()
        return resp.json().get("result")

    def _key(self, manifest_id: str, block_index: int, chunk_index: int) -> str:
        return f"{self._prefix}:{manifest_id}:b{block_index}:c{chunk_index}"

    def _scan_pattern(self, manifest_id: str) -> str:
        return f"{self._prefix}:{manifest_id}:*"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            ttl_seconds=self._ttl,
            rate_limit_per_min=10_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk = Chunk.decode(encoded_chunk)
        key = self._key(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        if self._ttl is not None:
            await self._cmd("SET", key, encoded_chunk, "EX", self._ttl)
        else:
            await self._cmd("SET", key, encoded_chunk)
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=key)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        value = await self._cmd("GET", ref.location)
        if value is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return value

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        result = await self._cmd("DEL", ref.location)
        return bool(result)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        pattern = self._scan_pattern(manifest_id)
        cursor = 0
        keys: list[str] = []
        while True:
            result = await self._cmd("SCAN", cursor, "MATCH", pattern, "COUNT", 100)
            cursor = int(result[0])
            keys.extend(result[1])
            if cursor == 0:
                break
        return [StoredChunkRef(adapter_name=_ADAPTER_NAME, location=k) for k in keys]

    async def close(self) -> None:
        if self._session is not None:
            await self._session.aclose()
            self._session = None

    async def health_check(self) -> bool:
        try:
            result = await self._cmd("PING")
            return result == "PONG"
        except Exception:
            return False
