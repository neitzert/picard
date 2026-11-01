"""Sina Weibo status adapter -- stores chunks as Weibo statuses."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "weibo-post"
_API_DOCS_URL  = "https://open.weibo.com/wiki/API"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2545450b430cbb52"
_AUTH_TYPE     = "none"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class WeiboPostAdapter(Adapter):
    def __init__(self, *, access_token: str = "") -> None:
        self._token = access_token
        self._base = "https://api.weibo.com/2"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=280,
                              persistent=True, ordered=False,
                              tags={"substrate": "weibo-status", "region": "cn"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest = _manifest_from(encoded_chunk)
        status = f"#picard_{manifest}# {encoded_chunk}"[:140]
        s = await self._sess()
        async with s.post(f"{self._base}/statuses/update.json",
                          data={"status": status, "access_token": self._token}) as r:
            r.raise_for_status()
            data = await r.json()
        weibo_id = str(data["id"])
        self._reg[token] = (weibo_id, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "id": weibo_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]][1]
        s = await self._sess()
        async with s.get(f"{self._base}/statuses/show.json",
                         params={"id": loc["id"], "access_token": self._token}) as r:
            r.raise_for_status()
            data = await r.json()
        text = data.get("text", "")
        for line in text.splitlines():
            if line.startswith("PCHK:"):
                return line
        raise KeyError(f"chunk not found: {loc['id']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        s = await self._sess()
        async with s.post(f"{self._base}/statuses/destroy.json",
                          data={"id": loc["id"], "access_token": self._token}) as r:
            r.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t, "id": wid}))
                for t, (wid, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/account/get_uid.json",
                             params={"access_token": self._token}) as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
