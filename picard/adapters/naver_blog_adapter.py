"""Naver Blog adapter -- stores chunks as Naver blog posts."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "naver-blog"
_API_DOCS_URL  = "https://developers.naver.com/docs/blog/api/"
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


class NaverBlogAdapter(Adapter):
    def __init__(self, *, access_token: str = "") -> None:
        self._token = access_token
        self._base = "https://openapi.naver.com"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=4096,
                              persistent=True, ordered=False,
                              tags={"substrate": "naver-blog-post", "region": "kr"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest = _manifest_from(encoded_chunk)
        s = await self._sess()
        async with s.post(f"{self._base}/blog/v1/posts",
                          json={"title": f"picard-{token}",
                                "contents": encoded_chunk,
                                "tags": [f"picard_{manifest}"]}) as r:
            r.raise_for_status()
            data = await r.json()
        post_id = str(data.get("logNo", token))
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
        s = await self._sess()
        async with s.delete(f"{self._base}/blog/v1/posts/{loc['post_id']}") as r:
            return r.status < 400

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "post_id": pid}))
                for t, (pid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/v1/nid/me") as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
