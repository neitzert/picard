"""BambooHR custom field adapter -- stores chunks in employee custom fields.

Each write_chunk creates an employee record with chunk in a custom field.
Requires: aiohttp, BambooHR API key and subdomain.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bamboohr-field"
_API_DOCS_URL  = "https://documentation.bamboohr.com/reference/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BamboohrFieldAdapter(Adapter):

    def __init__(self, *, api_key: str = "", subdomain: str = "") -> None:
        self._api_key = api_key
        self._subdomain = subdomain
        self._session = None

    def _base_url(self) -> str:
        return f"https://api.bamboohr.com/api/gateway.php/{self._subdomain}/v1"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            import base64
            creds = base64.b64encode(f"{self._api_key}:x".encode()).decode()
            headers = {
                "Authorization": f"Basic {creds}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            }
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,bamboohr-api-key", "substrate": "bamboohr-employee-field"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "firstName": "Picard",
            "lastName": token,
            "workEmail": f"picard-{token}@picard.invalid",
            "customPicardChunk": encoded_chunk,
            "customPicardManifest": manifest_id,
        }
        async with session.post(f"{self._base_url()}/employees/", json=payload) as resp:
            resp.raise_for_status()
            location = resp.headers.get("Location", "")
            emp_id = location.rstrip("/").split("/")[-1]
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"employee_id": emp_id, "token": token}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._get_session()
        url = f"{self._base_url()}/employees/{loc['employee_id']}"
        params = {"fields": "customPicardChunk"}
        async with session.get(url, params=params) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data.get("customPicardChunk", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._get_session()
        url = f"{self._base_url()}/employees/{loc['employee_id']}"
        async with session.delete(url) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        # BambooHR does not support SOQL-style filtering; return empty for now
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url()}/employees/directory") as resp:
                return resp.status in (200, 403)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
