"""Cara.app post adapter -- stores chunks as Cara art posts."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "cara-app"
_API_DOCS_URL  = "https://cara.app/"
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


class CaraAppAdapter(Adapter):
    """Stores chunks as Cara.app posts (caption field).

    Cara uses a JWT obtained via the web login endpoint.
    """

    def __init__(self, *, email: str = "", password: str = "") -> None:
        self._email = email
        self._password = password
        self._base = "https://cara.app/api"
        self._jwt: str | None = None
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _auth(self) -> str:
        if self._jwt:
            return self._jwt
        s = await self._sess()
        async with s.post(f"{self._base}/auth/login",
                          json={"email": self._email,
                                "password": self._password}) as r:
            r.raise_for_status()
            data = await r.json()
        self._jwt = data["token"]
        return self._jwt

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=2000,
                              persistent=True, ordered=False,
                              tags={"substrate": "cara-post"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        jwt = await self._auth()
        s = await self._sess()
        async with s.post(f"{self._base}/posts",
                          headers={"Authorization": f"Bearer {jwt}"},
                          json={"caption": encoded_chunk,
                                "tags": ["picard"]}) as r:
            r.raise_for_status()
            data = await r.json()
        post_id = str(data.get("id", token))
        self._reg[token] = (post_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "post_id": post_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        raise KeyError(f"chunk not found: {loc['post_id']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        jwt = await self._auth()
        s = await self._sess()
        async with s.delete(f"{self._base}/posts/{loc['post_id']}",
                            headers={"Authorization": f"Bearer {jwt}"}) as r:
            return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "post_id": pid}))
                for t, (pid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            await self._auth()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
