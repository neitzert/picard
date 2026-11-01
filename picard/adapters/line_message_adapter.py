"""LINE Messaging API adapter -- stores chunks as LINE push messages."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "line-message"
_API_DOCS_URL  = "https://developers.line.biz/en/docs/messaging-api/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:61538efc21a1c96f"
_AUTH_TYPE     = "none"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class LineMessageAdapter(Adapter):
    def __init__(self, *, channel_access_token: str = "", user_id: str = "") -> None:
        self._token = channel_access_token
        self._user_id = user_id
        self._base = "https://api.line.me"
        self._reg: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}",
                         "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=5000,
                              persistent=False, ordered=False,
                              tags={"substrate": "line-push-message"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base}/v2/bot/message/push",
                          json={"to": self._user_id,
                                "messages": [{"type": "text",
                                              "text": encoded_chunk}]}) as r:
            r.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        t = loc["token"]
        if t not in self._reg:
            raise KeyError(f"chunk not found: {t}")
        return self._reg[t]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._reg.pop(loc["token"], None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t}))
                for t, c in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/v2/bot/info") as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
