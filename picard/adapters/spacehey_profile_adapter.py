"""SpaceHey profile adapter -- stores chunks in SpaceHey profile about sections."""

from __future__ import annotations
import json, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "spacehey-profile"
_API_DOCS_URL  = "https://spacehey.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:0865aa1f4a6e004e"
_AUTH_TYPE     = "none"

def _manifest_from(chunk: str) -> str:
    try:
        p = chunk.split(":")
        if p[0] == "PCHK" and len(p) >= 3:
            return p[2]
    except Exception:
        pass
    return ""


class SpaceheyProfileAdapter(Adapter):
    """Stores chunks in the SpaceHey user profile's 'About Me' section.

    SpaceHey does not have a public API; this uses the session-cookie
    form POST approach.  The entire section is replaced on each write,
    so this adapter is effectively single-slot.  Use only for
    single-chunk manifests or chain multiple accounts.
    """

    def __init__(self, *, session_cookie: str = "") -> None:
        self._cookie = session_cookie
        self._base = "https://spacehey.com"
        self._reg: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Cookie": self._cookie,
                         "User-Agent": "Mozilla/5.0"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=5000,
                              persistent=True, ordered=False,
                              tags={"substrate": "spacehey-about"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base}/settings/profile",
                          data={"about": encoded_chunk,
                                "section": "about"}) as r:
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
        found = loc["token"] in self._reg
        self._reg.pop(loc["token"], None)
        return found

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": t}))
                for t, c in self._reg.items()
                if _manifest_from(c) == manifest_id]

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/") as r:
                return r.status < 400
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
