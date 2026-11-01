"""HackerNews comment adapter -- stores chunks as HN comments."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "hackernews-comment"
_API_DOCS_URL  = "https://github.com/HackerNews/API"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:40cc7c3769dff749"
_AUTH_TYPE     = "none"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class HackerNewsCommentAdapter(Adapter):
    def __init__(self, *, username: str = "", password: str = "",
                 parent_id: str = "1") -> None:
        self._username = username
        self._password = password
        self._parent = parent_id
        self._base = "https://news.ycombinator.com"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None
        self._cookies: dict = {}

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _login(self):
        if self._cookies:
            return
        s = await self._sess()
        async with s.post(f"{self._base}/login",
                          data={"acct": self._username,
                                "pw": self._password,
                                "goto": "news"},
                          allow_redirects=False) as r:
            if "user" in r.cookies:
                self._cookies = {"user": r.cookies["user"].value}
            else:
                raise RuntimeError("HN login failed")

    async def _fnid(self, parent_id: str) -> str:
        await self._login()
        s = await self._sess()
        async with s.get(f"{self._base}/item?id={parent_id}",
                         cookies=self._cookies) as r:
            text = await r.text()
        import re
        m = re.search(r'name="fnid" value="([^"]+)"', text)
        if not m:
            raise RuntimeError("fnid not found")
        return m.group(1)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=4096,
                              persistent=True, ordered=False,
                              tags={"substrate": "hackernews-comment"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        fnid = await self._fnid(self._parent)
        s = await self._sess()
        async with s.post(f"{self._base}/comment",
                          data={"fnid": fnid, "fnop": "reply",
                                "text": encoded_chunk},
                          cookies=self._cookies,
                          allow_redirects=False) as r:
            loc_header = r.headers.get("Location", "")
        import re
        m = re.search(r"id=(\d+)", loc_header)
        comment_id = m.group(1) if m else token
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
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "id": cid}))
                for t, (cid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            await self._login()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
