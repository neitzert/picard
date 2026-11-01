"""PagerDuty adapter -- stores chunks as incident notes.

Data is stored inside PagerDuty incident bodies and notes.

Requires: pip install picard-store[pagerduty]  (uses aiohttp)
"""

from __future__ import annotations

import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_URL = "https://api.pagerduty.com"
_API_DOCS_URL  = "https://developer.pagerduty.com/api-reference/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:9aa8f4b39ede4dbe"
_AUTH_TYPE     = "api-key"


class PagerDutyAdapter(Adapter):
    """Scatter chunks into PagerDuty incidents."""

    def __init__(
        self,
        api_key: str,
        service_id: str,
        from_email: str,
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._api_key = api_key
        self._service_id = service_id
        self._from_email = from_email
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None


    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name="pagerduty",
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
            rate_limit_per_min=60,
            ttl_seconds=None,
        )

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Token token={self._api_key}",
            "Content-Type": "application/json",
            "From": self._from_email,
        }

    def _manifest_id_from_chunk(self, chunk: str) -> str:
        try:
            parts = chunk.split(":")
            if parts[0] == "PCHK" and len(parts) >= 3:
                return parts[2]
        except Exception:
            pass
        return ""

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex[:12]
        payload = {
            "incident": {
                "type": "incident",
                "title": f"PICARD:{chunk_id}",
                "service": {
                    "id": self._service_id,
                    "type": "service_reference",
                },
                "body": {
                    "type": "incident_body",
                    "details": encoded_chunk,
                },
            }
        }

        session = await self._get_session()
        async with session.post(
            f"{_API_URL}/incidents",
            json=payload,
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()

        incident_id = data.get("incident", {}).get("id", chunk_id)
        location = f"pagerduty://{self._service_id}/{incident_id}"
        self._cache[location] = encoded_chunk
        return StoredChunkRef(adapter_name="pagerduty", location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._cache:
            return self._cache[ref.location]
        incident_id = ref.location.rsplit("/", 1)[-1]
        session = await self._get_session()
        async with session.get(
            f"{_API_URL}/incidents/{incident_id}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("incident", {}).get("body", {}).get("details", "")
        if not chunk:
            raise KeyError(f"pagerduty incident {incident_id} has no body details")
        self._cache[ref.location] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        incident_id = ref.location.rsplit("/", 1)[-1]
        try:
            session = await self._get_session()
            async with session.put(
                f"{_API_URL}/incidents/{incident_id}",
                json={"incident": {"type": "incident", "status": "resolved"}},
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name="pagerduty", location=loc)
            for loc, chunk in self._cache.items()
            if self._manifest_id_from_chunk(chunk) == manifest_id
        ]

    async def health_check(self) -> bool:
        try:
            headers = {
                "Authorization": f"Token token={self._api_key}",
                "Content-Type": "application/json",
            }
            session = await self._get_session()
            async with session.get(
                f"{_API_URL}/abilities",
                headers=headers,
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {
            "used_bytes": used,
            "free_bytes": None,
            "total_bytes": None,
            "chunk_count": len(self._cache),
        }
