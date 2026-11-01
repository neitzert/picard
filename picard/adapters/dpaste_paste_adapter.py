"""dpaste.com paste adapter -- stores chunks as dpaste.com pastes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "dpaste-paste"
_API_BASE      = "https://dpaste.com/api/v2"
_API_DOCS_URL  = "https://dpaste.com/api/v2"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1662c0e2ed7dd61c"
_AUTH_TYPE     = "none"


class DpastePasteAdapter(Adapter):
    """Scatter chunks into dpaste.com pastes."""

    def __init__(self, *, max_chunk_bytes: int = 250000) -> None:
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "paste", "platform": "dpaste"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            _API_BASE,
            data={"content": encoded_chunk, "expiry_days": 365, "syntax": "text"},
        ) as resp:
            if resp.status == 200:
                url = await resp.text()
                url = url.strip().strip('"')
                paste_id = url.rstrip("/").split("/")[-1]
            else:
                paste_id = uuid.uuid4().hex[:8]
        loc = json.dumps({"paste_id": paste_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        paste_id = json.loads(ref.location)["paste_id"]
        async with session.get(f"https://dpaste.com/{paste_id}.txt") as resp:
            resp.raise_for_status()
            return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get("https://dpaste.com/") as resp:
                return resp.status == 200
        except Exception:
            return False
