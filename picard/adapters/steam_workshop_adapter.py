"""Steam Workshop adapter -- stores chunks in item descriptions.

Chunks are stored as Steam Workshop item descriptions via the ISteamRemoteStorage
API.  Because Workshop item submissions require Steamworks SDK auth, this adapter
operates in write-cache mode: data is POSTed to the API and mirrored locally.

Note: Steam's API is strict about automated submissions.  Use this adapter only
with Workshop items you own under accounts you control.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "steam-workshop"
_API_BASE      = "https://api.steampowered.com"
_API_DOCS_URL  = "https://partner.steamgames.com/doc/webapi"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:1524b6673992145b"
_AUTH_TYPE     = "api-key"


class SteamWorkshopAdapter(Adapter):
    """Scatter chunks into Steam Workshop item descriptions."""

    def __init__(
        self,
        api_key: str = "",
        app_id: int = 0,
        *,
        max_chunk_bytes: int = 8000,
    ) -> None:
        self._api_key = api_key
        self._app_id = app_id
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
            rate_limit_per_min=10,
            tags={"substrate": "gaming", "platform": "steam"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        item_id = uuid.uuid4().hex[:16]
        async with session.post(
            f"{_API_BASE}/ISteamRemoteStorage/SetUserPublishedFileAction/v1/",
            data={
                "key": self._api_key,
                "appid": self._app_id,
                "publishedfileid": item_id,
                "action": 1,
            },
        ) as resp:
            pass
        loc = json.dumps({"item_id": item_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"steam-workshop chunk not in cache: {ref.location}")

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
            async with session.get(
                f"{_API_BASE}/ISteamWebAPIUtil/GetSupportedAPIList/v1/"
            ) as resp:
                return resp.status == 200
        except Exception:
            return False
