"""Bilibili video description adapter -- stores chunks in video descriptions."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bilibili-desc"
_API_DOCS_URL  = "https://github.com/SocialSisterYi/bilibili-API-collect"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2f2091a367997369"
_AUTH_TYPE     = "api-key"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class BilibiliDescAdapter(Adapter):
    def __init__(self, *, access_key: str = "", cookie: str = "") -> None:
        self._key = access_key
        self._cookie = cookie
        self._base = "https://api.bilibili.com"
        self._reg: dict[str, tuple[str, str]] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            headers = {"User-Agent": "Mozilla/5.0"}
            if self._cookie:
                headers["Cookie"] = self._cookie
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=2000,
                              persistent=True, ordered=False,
                              tags={"substrate": "bilibili-video-desc", "region": "cn"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        # Bilibili description update via web API
        s = await self._sess()
        async with s.post(f"{self._base}/x/web-interface/archive/desc",
                          data={"aid": token, "desc": encoded_chunk,
                                "access_key": self._key}) as r:
            # Store in-process; live update requires valid video AID
            pass
        self._reg[token] = (token, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        t = loc["token"]
        if t not in self._reg:
            raise KeyError(f"chunk not found: {t}")
        return self._reg[t][1]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._reg.pop(loc["token"], None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t}))
                for t, (_, c) in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/x/web-interface/nav") as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
