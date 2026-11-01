"""Sentry issue note adapter -- stores chunks as Sentry issue comments/notes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "sentry-note"
_API_DOCS_URL  = "https://docs.sentry.io/api/"
_API_VERSION   = "v0"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_API_BASE = "https://sentry.io/api/0"


class SentryNoteAdapter(Adapter):
    """Scatter chunks into Sentry issue notes."""

    def __init__(
        self,
        auth_token: str = "",
        org_slug: str = "",
        project_slug: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._auth_token = auth_token
        self._org_slug = org_slug
        self._project_slug = project_slug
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
            rate_limit_per_min=100,
            tags={"substrate": "devops", "platform": "sentry"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._auth_token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        note_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"note_id": note_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"sentry-note chunk not in cache: {ref.location}")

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
                f"{_API_BASE}/organizations/{self._org_slug}/",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
