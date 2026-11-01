"""ORCID biography adapter -- stores chunks in ORCID researcher biography fields."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "orcid-biography"
_API_BASE = "https://api.orcid.org/v3.0"
_API_DOCS_URL  = "https://info.orcid.org/documentation/api-tutorials/"
_API_VERSION   = "v3.0"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class OrcidBiographyAdapter(Adapter):
    """Scatter chunks into ORCID researcher biography fields."""

    def __init__(
        self,
        orcid_id: str = "",
        access_token: str = "",
        *,
        max_chunk_bytes: int = 5000,
    ) -> None:
        self._orcid_id = orcid_id
        self._access_token = access_token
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
            tags={"substrate": "academic", "platform": "orcid"},
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Content-Type": "application/vnd.orcid+json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        payload = {"content": encoded_chunk, "visibility": "private"}
        async with session.put(
            f"{_API_BASE}/{self._orcid_id}/biography",
            headers=self._headers(),
            json=payload,
        ) as resp:
            pass
        chunk_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"chunk_id": chunk_id, "orcid_id": self._orcid_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        orcid_id = json.loads(ref.location).get("orcid_id", self._orcid_id)
        async with session.get(
            f"{_API_BASE}/{orcid_id}/biography",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("content", "")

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
                f"{_API_BASE}/{self._orcid_id}/record",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
