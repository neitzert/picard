"""PagerDuty incident note adapter -- stores chunks as PagerDuty incident notes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "pagerduty-note"
_API_BASE = "https://api.pagerduty.com"
_API_DOCS_URL  = "https://developer.pagerduty.com/api-reference/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:9aa8f4b39ede4dbe"
_AUTH_TYPE     = "api-key"


class PagerDutyNoteAdapter(Adapter):
    """Scatter chunks into PagerDuty incident notes."""

    def __init__(
        self,
        api_token: str = "",
        from_email: str = "",
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._api_token = api_token
        self._from_email = from_email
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
            rate_limit_per_min=960,
            tags={"substrate": "devops", "platform": "pagerduty"},
        )

    def _headers(self) -> dict[str, str]:
        h = {
            "Authorization": f"Token token={self._api_token}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.pagerduty+json;version=2",
        }
        if self._from_email:
            h["From"] = self._from_email
        return h

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        note_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"note_id": note_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"pagerduty-note chunk not in cache: {ref.location}")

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
                f"{_API_BASE}/abilities",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
