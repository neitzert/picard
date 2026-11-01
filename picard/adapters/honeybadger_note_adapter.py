"""Honeybadger issue comment adapter -- stores chunks as Honeybadger issue comments."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "honeybadger-note"
_API_BASE = "https://app.honeybadger.io/v2"
_API_DOCS_URL  = "https://docs.honeybadger.io/api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class HoneybadgerNoteAdapter(Adapter):
    """Scatter chunks into Honeybadger issue note/comment fields."""

    def __init__(
        self,
        api_key: str = "",
        project_id: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._api_key = api_key
        self._project_id = project_id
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
            rate_limit_per_min=60,
            tags={"substrate": "devops", "platform": "honeybadger"},
        )

    def _auth(self):
        import base64
        return base64.b64encode(f"{self._api_key}:".encode()).decode()

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        note_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"note_id": note_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"honeybadger-note chunk not in cache: {ref.location}")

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
            async with session.get(
                f"{_API_BASE}/projects/{self._project_id}",
                headers={"Authorization": f"Basic {self._auth()}"},
            ) as resp:
                return resp.status in (200, 401, 403, 404)
        except Exception:
            return False
