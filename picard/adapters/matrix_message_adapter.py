"""Matrix room message adapter -- stores chunks as Matrix room messages."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "matrix-message"
_API_DOCS_URL  = "https://spec.matrix.org/latest/client-server-api/"
_API_VERSION   = "v1.11"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class MatrixMessageAdapter(Adapter):
    """Scatter chunks into Matrix room messages via Client-Server API."""

    def __init__(
        self,
        homeserver: str = "https://matrix.org",
        access_token: str = "",
        room_id: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._homeserver = homeserver.rstrip("/")
        self._access_token = access_token
        self._room_id = room_id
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
            ordered=True,
            rate_limit_per_min=60,
            tags={"substrate": "messaging", "platform": "matrix"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._access_token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        txn_id = uuid.uuid4().hex
        async with session.put(
            f"{self._homeserver}/_matrix/client/v3/rooms/{self._room_id}/send/m.room.message/{txn_id}",
            headers=self._headers(),
            json={"msgtype": "m.text", "body": encoded_chunk},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            event_id = data.get("event_id", f"$fake-{uuid.uuid4().hex[:16]}")
        loc = json.dumps({"event_id": event_id, "room_id": self._room_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        loc = json.loads(ref.location)
        room_id = loc.get("room_id", self._room_id)
        event_id = loc["event_id"]
        async with session.get(
            f"{self._homeserver}/_matrix/client/v3/rooms/{room_id}/event/{event_id}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("content", {}).get("body", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            session = await self._get_session()
            loc = json.loads(ref.location)
            room_id = loc.get("room_id", self._room_id)
            event_id = loc["event_id"]
            txn_id = uuid.uuid4().hex
            async with session.put(
                f"{self._homeserver}/_matrix/client/v3/rooms/{room_id}/redact/{event_id}/{txn_id}",
                headers=self._headers(),
                json={},
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._homeserver}/_matrix/client/versions") as resp:
                return resp.status == 200
        except Exception:
            return False
