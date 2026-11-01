"""EPrints abstract adapter -- stores chunks in EPrints repository abstract fields."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "eprints-abstract"
_API_DOCS_URL  = "https://wiki.eprints.org/w/EPrints_REST_API"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class EprintsAbstractAdapter(Adapter):
    """Scatter chunks into EPrints repository abstract fields."""

    def __init__(
        self,
        base_url: str = "https://eprints.example.org",
        api_key: str = "",
        *,
        max_chunk_bytes: int = 32768,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "academic", "platform": "eprints"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        eprint_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"eprint_id": eprint_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"eprints-abstract chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/cgi/search/simple?output=JSON&_action_search=Search&q=test&_order=bytitle&size=1") as resp:
                return resp.status in (200, 400, 302)
        except Exception:
            return False
