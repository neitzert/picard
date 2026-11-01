"""DataCite DOI metadata adapter -- stores chunks in DataCite DOI description fields."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "datacite-description"
_API_BASE = "https://api.datacite.org"
_API_DOCS_URL  = "https://support.datacite.org/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class DataciteDescriptionAdapter(Adapter):
    """Scatter chunks into DataCite DOI description metadata fields."""

    def __init__(
        self,
        repository_id: str = "",
        password: str = "",
        *,
        max_chunk_bytes: int = 32768,
    ) -> None:
        self._repository_id = repository_id
        self._password = password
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
            tags={"substrate": "academic", "platform": "datacite"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        suffix = uuid.uuid4().hex[:16]
        doi = f"10.{self._repository_id.split('.')[0] or '99999'}/picard-{suffix}"
        payload = {
            "data": {
                "type": "dois",
                "attributes": {
                    "doi": doi,
                    "descriptions": [{"description": encoded_chunk, "descriptionType": "Other"}],
                    "state": "draft",
                },
            }
        }
        import base64
        auth = base64.b64encode(f"{self._repository_id}:{self._password}".encode()).decode()
        async with session.post(
            f"{_API_BASE}/dois",
            json=payload,
            headers={"Authorization": f"Basic {auth}", "Content-Type": "application/vnd.api+json"},
        ) as resp:
            pass
        loc = json.dumps({"doi": doi})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        doi = json.loads(ref.location)["doi"]
        async with session.get(f"{_API_BASE}/dois/{doi}") as resp:
            resp.raise_for_status()
            data = await resp.json()
            descs = data.get("data", {}).get("attributes", {}).get("descriptions", [])
            if descs:
                return descs[0].get("description", "")
            raise KeyError(f"datacite doi not found: {doi}")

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
            async with session.get(f"{_API_BASE}/dois?page[size]=1") as resp:
                return resp.status == 200
        except Exception:
            return False
