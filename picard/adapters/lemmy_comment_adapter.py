"""Lemmy comment adapter -- stores chunks as Lemmy comments on a post."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "lemmy-comment"
_API_DOCS_URL  = "https://join-lemmy.org/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class LemmyCommentAdapter(Adapter):
    def __init__(self, *, instance_url: str = "", username: str = "",
                 password: str = "", post_id: int = 1) -> None:
        self._base = instance_url.rstrip("/")
        self._username = username
        self._password = password
        self._post_id = post_id
        self._jwt: str | None = None
        self._reg: dict[str, tuple[int, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Content-Type": "application/json"})
        return self._session

    async def _get_jwt(self) -> str:
        if not self._jwt:
            s = await self._sess()
            async with s.post(f"{self._base}/api/v3/user/login",
                              json={"username_or_email": self._username,
                                    "password": self._password}) as r:
                r.raise_for_status()
                self._jwt = (await r.json())["jwt"]
        return self._jwt

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=50000,
                              persistent=True, ordered=False,
                              tags={"substrate": "lemmy-comment", "protocol": "activitypub"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        jwt = await self._get_jwt()
        s = await self._sess()
        async with s.post(f"{self._base}/api/v3/comment",
                          json={"auth": jwt, "post_id": self._post_id,
                                "content": encoded_chunk}) as r:
            r.raise_for_status()
            data = await r.json()
        comment_id = data["comment_view"]["comment"]["id"]
        self._reg[token] = (comment_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "comment_id": comment_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        s = await self._sess()
        async with s.get(f"{self._base}/api/v3/comment",
                         params={"id": loc["comment_id"]}) as r:
            r.raise_for_status()
            data = await r.json()
        return data["comment_view"]["comment"]["content"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        jwt = await self._get_jwt()
        s = await self._sess()
        async with s.post(f"{self._base}/api/v3/comment/delete",
                          json={"auth": jwt, "comment_id": loc["comment_id"],
                                "deleted": True}) as r:
            return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "comment_id": cid}))
                for t, (cid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/api/v3/site") as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
