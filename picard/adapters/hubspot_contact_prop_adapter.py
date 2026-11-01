"""HubSpot contact properties adapter -- stores chunks in HubSpot contact records.

Each write_chunk creates a contact with chunk in a custom property.
list_chunks searches contacts by picard_manifest property.

Requires: aiohttp, HubSpot private app access token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hubspot-contact-prop"
_BASE_URL = "https://api.hubapi.com"
_API_DOCS_URL = "https://developers.hubspot.com/docs/api/crm/contacts"
_API_VERSION = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HubspotContactPropAdapter(Adapter):

    def __init__(self, *, access_token: str = "") -> None:
        self._access_token = access_token
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            headers = {"Content-Type": "application/json"}
            if self._access_token:
                headers["Authorization"] = f"Bearer {self._access_token}"
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={"requires": "aiohttp,hubspot-access-token", "substrate": "hubspot-contact-property"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "properties": {
                "picard_token": token,
                "picard_chunk": encoded_chunk,
                "picard_manifest": manifest_id,
                "email": f"picard-{token}@picard.invalid",
                "firstname": "Picard",
                "lastname": token,
            }
        }
        async with session.post(f"{_BASE_URL}/crm/v3/objects/contacts", json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
            contact_id = data["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": contact_id, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._get_session()
        url = f"{_BASE_URL}/crm/v3/objects/contacts/{loc['id']}"
        params = {"properties": "picard_chunk"}
        async with session.get(url, params=params) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["properties"]["picard_chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._get_session()
        url = f"{_BASE_URL}/crm/v3/objects/contacts/{loc['id']}"
        async with session.delete(url) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        payload = {
            "filterGroups": [{"filters": [{"propertyName": "picard_manifest", "operator": "EQ", "value": manifest_id}]}],
            "properties": ["picard_chunk", "picard_token"],
        }
        async with session.post(f"{_BASE_URL}/crm/v3/objects/contacts/search", json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for result in data.get("results", []):
            props = result.get("properties", {})
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"id": result["id"], "token": props.get("picard_token", "")}),
            ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE_URL}/crm/v3/owners/") as resp:
                return resp.status in (200, 403)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
