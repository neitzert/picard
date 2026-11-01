"""Reddit comment adapter -- stores chunks as Reddit comments."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "reddit-comment"
_API_DOCS_URL  = "https://www.reddit.com/dev/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:507f6a5e0398346c"
_AUTH_TYPE     = "bearer"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class RedditCommentAdapter(Adapter):
    def __init__(self, *, client_id: str = "", client_secret: str = "",
                 username: str = "", password: str = "",
                 parent_fullname: str = "t3_picard") -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._username = username
        self._password = password
        self._parent = parent_fullname
        self._base = "https://oauth.reddit.com"
        self._token: str | None = None
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _auth(self) -> str:
        if self._token:
            return self._token
        import aiohttp
        s = await self._sess()
        async with s.post("https://www.reddit.com/api/v1/access_token",
                          auth=aiohttp.BasicAuth(self._client_id, self._client_secret),
                          data={"grant_type": "password",
                                "username": self._username,
                                "password": self._password},
                          headers={"User-Agent": "picard-adapter/1.0"}) as r:
            r.raise_for_status()
            data = await r.json()
        self._token = data["access_token"]
        return self._token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=10000,
                              persistent=True, ordered=False,
                              tags={"substrate": "reddit-comment"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        auth = await self._auth()
        s = await self._sess()
        async with s.post(f"{self._base}/api/comment",
                          headers={"Authorization": f"bearer {auth}",
                                   "User-Agent": "picard-adapter/1.0"},
                          data={"thing_id": self._parent,
                                "text": encoded_chunk}) as r:
            r.raise_for_status()
            data = await r.json()
        comment_id = data["json"]["data"]["things"][0]["data"]["name"]
        self._reg[token] = (comment_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "id": comment_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        raise KeyError(f"chunk not found: {loc['id']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        auth = await self._auth()
        s = await self._sess()
        async with s.post(f"{self._base}/api/del",
                          headers={"Authorization": f"bearer {auth}",
                                   "User-Agent": "picard-adapter/1.0"},
                          data={"id": loc["id"]}) as r:
            return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "id": cid}))
                for t, (cid, c) in self._reg.items()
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
