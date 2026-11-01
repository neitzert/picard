"""Protocols.io adapter -- stores chunks as protocol descriptions."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "protocols-io"
_API_DOCS_URL  = "https://www.protocols.io/developers"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class ProtocolsIoAdapter(Adapter):
    def __init__(self, *, access_token: str = "") -> None:
        self._token = access_token
        self._base = "https://www.protocols.io/api/v3"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=100_000,
                              persistent=True, ordered=False,
                              tags={"substrate": "protocols-io-description",
                                    "category": "academic"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest = _manifest_from(encoded_chunk)
        s = await self._sess()
        async with s.post(f"{self._base}/protocols",
                          data={"title": f"picard-{token}",
                                "description": encoded_chunk,
                                "private": 1,
                                "tags": [f"picard-{manifest}"]}) as r:
            r.raise_for_status()
            data = await r.json()
        protocol_id = str(data.get("id", token))
        self._reg[token] = (protocol_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "protocol_id": protocol_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        s = await self._sess()
        async with s.get(f"{self._base}/protocols/{loc['protocol_id']}") as r:
            r.raise_for_status()
            data = await r.json()
        return data.get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        s = await self._sess()
        async with s.delete(f"{self._base}/protocols/{loc['protocol_id']}") as r:
            return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "protocol_id": pid}))
                for t, (pid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/users/me") as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
