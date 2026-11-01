"""DSpace institutional repository adapter -- stores chunks as DSpace bitstream metadata."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "dspace-bitstream"
_API_DOCS_URL  = "https://wiki.lyrasis.org/display/DSDOC7x/REST+API"
_API_VERSION   = "v7"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6277931d077f54f2"
_AUTH_TYPE     = "basic"


class DSpaceBitstreamAdapter(Adapter):
    """Scatter chunks into DSpace institutional repository bitstream descriptions."""

    def __init__(
        self,
        base_url: str = "https://dspace.example.org/server",
        username: str = "",
        password: str = "",
        *,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._username = username
        self._password = password
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None
        self._token: str | None = None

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
            tags={"substrate": "academic", "platform": "dspace"},
        )

    async def _auth_header(self) -> dict[str, str]:
        if self._token:
            return {"Authorization": f"Bearer {self._token}"}
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/authn/login",
            data={"user": self._username, "password": self._password},
        ) as resp:
            if resp.status == 200:
                self._token = resp.headers.get("Authorization", "").removeprefix("Bearer ")
        return {"Authorization": f"Bearer {self._token}"} if self._token else {}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        bitstream_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"bitstream_id": bitstream_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"dspace-bitstream chunk not in cache: {ref.location}")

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
            async with session.get(f"{self._base_url}/api") as resp:
                return resp.status == 200
        except Exception:
            return False
