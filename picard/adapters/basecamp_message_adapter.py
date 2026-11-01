"""Basecamp adapter -- stores chunks in message board posts."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "basecamp-message"
_API_BASE = "https://3.basecampapi.com"
_API_DOCS_URL  = "https://github.com/basecamp/bc3-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:fe5938a4a6a7726f"
_AUTH_TYPE     = "bearer"


class BasecampMessageAdapter(Adapter):
    def __init__(self, account_id: str = "", access_token: str = "", project_id: str = "", message_board_id: str = "", max_chunk_bytes: int = 65536) -> None:
        self._account_id = account_id
        self._token = access_token
        self._project_id = project_id
        self._board_id = message_board_id
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json", "User-Agent": "PICARD/1.0"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "basecamp-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        base = f"{_API_BASE}/{self._account_id}/buckets/{self._project_id}/message_boards/{self._board_id}/messages.json"
        async with s.post(base, json={"subject": f"picard-{token}", "content": encoded_chunk, "status": "archived"}) as r:
            r.raise_for_status()
            data = await r.json()
            msg_id = data["id"]
        loc = json.dumps({"msg_id": msg_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        base = f"{_API_BASE}/{self._account_id}/buckets/{self._project_id}/messages/{loc['msg_id']}.json"
        async with s.get(base) as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("content", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        base = f"{_API_BASE}/{self._account_id}/buckets/{self._project_id}/recordings/{loc['msg_id']}/status/trashed.json"
        async with s.put(base) as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/authorization.json") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
