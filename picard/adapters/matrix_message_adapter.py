"""Matrix message adapter -- stores chunks as Matrix room messages."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "matrix-message"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class MatrixMessageAdapter(Adapter):
    """Stores chunks as Matrix room events using the Client-Server API."""

    def __init__(
        self,
        *,
        homeserver: str = "",
        access_token: str = "",
        room_id: str = "",
    ) -> None:
        self._hs = homeserver.rstrip("/")
        self._token = access_token
        self._room = room_id
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}"}

    def _base(self) -> str:
        return f"{self._hs}/_matrix/client/v3"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "matrix-event", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._hs and self._token and self._room:
            sess = await self._sess()
            txn_id = uuid.uuid4().hex
            content = {
                "msgtype": "m.text",
                "body": f"PICARD:{token}:{manifest_id}\n{encoded_chunk}",
            }
            async with sess.put(
                f"{self._base()}/rooms/{self._room}/send/m.room.message/{txn_id}",
                json=content,
                headers=self._headers(),
            ) as r:
                data = await r.json()
                if "event_id" in data:
                    loc["event_id"] = data["event_id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps(loc))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]["chunk"]
        raise KeyError(f"chunk {token} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)
        if self._hs and self._token and "event_id" in loc:
            sess = await self._sess()
            txn_id = uuid.uuid4().hex
            async with sess.put(
                f"{self._base()}/rooms/{self._room}/redact/{loc['event_id']}/{txn_id}",
                json={"reason": "picard delete"},
                headers=self._headers(),
            ):
                pass
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, e in self._reg.items()
            if e["manifest_id"] == manifest_id
        ]

    async def health_check(self) -> bool:
        if not self._hs or not self._token:
            return False
        try:
            sess = await self._sess()
            async with sess.get(
                f"{self._base()}/account/whoami",
                headers=self._headers(),
            ) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
