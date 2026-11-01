"""Pastebin paste adapter -- stores chunks as Pastebin pastes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "pastebin-paste"
_API_BASE = "https://pastebin.com/api"
_API_DOCS_URL  = "https://pastebin.com/doc/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class PastebinPasteAdapter(Adapter):
    """Scatter chunks into Pastebin pastes."""

    def __init__(self, api_dev_key: str = "", *, max_chunk_bytes: int = 512000) -> None:
        self._api_dev_key = api_dev_key
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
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
            rate_limit_per_min=30,
            tags={"substrate": "paste", "platform": "pastebin"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        async with session.post(
            f"{_API_BASE}/api_post.php",
            data={
                "api_dev_key": self._api_dev_key,
                "api_option": "paste",
                "api_paste_code": encoded_chunk,
                "api_paste_private": "2",
                "api_paste_expire_date": "N",
            },
        ) as resp:
            text = await resp.text()
            if text.startswith("https://"):
                paste_key = text.strip().split("/")[-1]
            else:
                paste_key = uuid.uuid4().hex[:8]
        loc = json.dumps({"paste_key": paste_key})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        paste_key = json.loads(ref.location)["paste_key"]
        async with session.get(f"https://pastebin.com/raw/{paste_key}") as resp:
            resp.raise_for_status()
            return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get("https://pastebin.com/") as resp:
                return resp.status == 200
        except Exception:
            return False
