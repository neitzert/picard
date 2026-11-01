"""Momento cache adapter -- stores chunks in Momento serverless cache.

Each chunk is a cache item keyed by ``{manifest_id}:b{block}:c{chunk}``.
A manifest index key ``{manifest_id}:__index`` tracks all chunk keys.

Requires: pip install momento
Environment: MOMENTO_API_KEY, MOMENTO_CACHE_NAME (default picard)
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "momento"
_INDEX_TTL     = 86_400 * 30  # 30 days
_API_DOCS_URL  = "https://docs.momentohq.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:608475e037e30bf0"
_AUTH_TYPE     = "api-key"


class MomentoAdapter(Adapter):
    """Scatter chunks into Momento serverless cache."""

    def __init__(
        self,
        api_key: str | None = None,
        cache_name: str | None = None,
        *,
        ttl_seconds: int = 86_400,
        max_chunk_bytes: int = 1_000_000,
    ) -> None:
        self._api_key = api_key or os.environ.get("MOMENTO_API_KEY", "")
        self._cache = cache_name or os.environ.get("MOMENTO_CACHE_NAME", "picard")
        self._ttl = ttl_seconds
        self._max = max_chunk_bytes
        self._client = None

    def _ensure_client(self):
        if self._client is not None:
            return self._client
        from datetime import timedelta

        from momento import CacheClient, Configurations, CredentialProvider

        self._client = CacheClient(
            configuration=Configurations.Laptop.v1(),
            credential_provider=CredentialProvider.from_string(self._api_key),
            default_ttl=timedelta(seconds=self._ttl),
        )
        return self._client

    def _key(self, manifest_id: str, block_index: int, chunk_index: int) -> str:
        return f"{manifest_id}:b{block_index}:c{chunk_index}"

    def _index_key(self, manifest_id: str) -> str:
        return f"{manifest_id}:__index"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            ttl_seconds=self._ttl,
            rate_limit_per_min=50_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        from datetime import timedelta

        from momento.responses import CacheGet, CacheSet

        client = self._ensure_client()
        chunk = Chunk.decode(encoded_chunk)
        key = self._key(chunk.manifest_id, chunk.block_index, chunk.chunk_index)

        resp = client.set(self._cache, key, encoded_chunk, timedelta(seconds=self._ttl))
        if not isinstance(resp, CacheSet.Success):
            raise RuntimeError(f"Momento set failed: {resp}")

        # Update manifest index
        index_key = self._index_key(chunk.manifest_id)
        get_resp = client.get(self._cache, index_key)
        if isinstance(get_resp, CacheGet.Hit):
            index = json.loads(get_resp.value_string)
        else:
            index = []
        if key not in index:
            index.append(key)
        client.set(self._cache, index_key, json.dumps(index), timedelta(seconds=_INDEX_TTL))

        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=key)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        from momento.responses import CacheGet

        client = self._ensure_client()
        resp = client.get(self._cache, ref.location)
        if isinstance(resp, CacheGet.Hit):
            return resp.value_string
        raise ValueError(f"chunk not found: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        from momento.responses import CacheGet

        client = self._ensure_client()
        client.delete(self._cache, ref.location)

        # Remove from index
        parts = ref.location.split(":")
        if len(parts) >= 1:
            manifest_id = parts[0]
            index_key = self._index_key(manifest_id)
            get_resp = client.get(self._cache, index_key)
            if isinstance(get_resp, CacheGet.Hit):
                index = json.loads(get_resp.value_string)
                index = [k for k in index if k != ref.location]
                from datetime import timedelta
                client.set(self._cache, index_key, json.dumps(index), timedelta(seconds=_INDEX_TTL))
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from momento.responses import CacheGet

        client = self._ensure_client()
        index_key = self._index_key(manifest_id)
        resp = client.get(self._cache, index_key)
        if not isinstance(resp, CacheGet.Hit):
            return []
        keys = json.loads(resp.value_string)
        return [StoredChunkRef(adapter_name=_ADAPTER_NAME, location=k) for k in keys]

    async def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None

    async def health_check(self) -> bool:
        try:
            client = self._ensure_client()
            from momento.responses import CacheGet

            resp = client.get(self._cache, "__picard_health_probe__")
            return isinstance(resp, (CacheGet.Hit, CacheGet.Miss))
        except Exception:
            return False
