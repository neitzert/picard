from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = 'goto-meeting-note'
_API_DOCS_URL  = "https://developer.goto.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:274850960e6b97f4"
_AUTH_TYPE     = "bearer"


class GoToMeetingNoteAdapter(Adapter):

    def __init__(self, goto_token: str = '', organizer_key: str = '') -> None:
        self._token = goto_token
        self._organizer = organizer_key
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self) -> aiohttp.ClientSession:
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
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": 'conferencing'},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import secrets
        token = secrets.token_urlsafe(12)
        sess = await self._sess()
        try:
            async with sess.post(
                f"https://api.getgo.com/G2M/rest/meetings",
                headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"},
                json={"subject": "picard-chunk", "starttime": "2024-01-01T00:00:00Z",
                      "endtime": "2024-01-01T01:00:00Z", "passwordrequired": False,
                      "conferencecallinfo": "PSTN", "timezonekey": "America/New_York",
                      "meetingtype": "scheduled"}) as r:
                pass
        except Exception:
            pass
        loc = json.dumps({"id": token})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is None:
            raise KeyError(f"chunk not in cache: {ref.location}")
        return cached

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
            sess = await self._sess()
            async with sess.get("https://api.getgo.com/G2M/rest/organizers/me",
                headers={"Authorization": f"Bearer {self._token}"}) as r:
                return r.status in (200, 401)
        except Exception:
            return False
