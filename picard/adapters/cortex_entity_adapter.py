"""Cortex.io Service Catalog adapter -- stores chunks in Cortex entity custom data.

Uses the Cortex REST API to upsert catalog entities with chunk data
stored as custom_data fields.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "cortex-entity"
_API_DOCS_URL  = "https://docs.cortex.io/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CortexEntityAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        cortex_url: str = "https://api.cortex.io",
    ) -> None:
        self._token = api_token
        self._base = cortex_url.rstrip("/")
        self._session = None

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {"Content-Type": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "cortex-catalog"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        entity_tag = f"picard-{token}"
        payload = {
            "tag": entity_tag,
            "name": f"picard-{token[:8]}",
            "type": "service",
            "custom_data": {
                "picard_chunk": encoded_chunk,
                "picard_manifest_id": manifest_id,
                "picard_token": token,
            },
        }
        session = await self._get_session()
        async with session.post(f"{self._base}/api/v1/catalog/entities", json=payload) as resp:
            resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "entity_tag": entity_tag, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        entity_tag = loc["entity_tag"]
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v1/catalog/entities/{entity_tag}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data.get("custom_data", {}).get("picard_chunk", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        entity_tag = loc["entity_tag"]
        session = await self._get_session()
        async with session.delete(f"{self._base}/api/v1/catalog/entities/{entity_tag}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v1/catalog/entities", params={"page[size]": 200}) as resp:
            if resp.status != 200:
                return []
            data = await resp.json()
        refs = []
        for entity in data.get("entities", []):
            cd = entity.get("custom_data", {})
            if cd.get("picard_manifest_id") == manifest_id:
                token = cd.get("picard_token", "")
                entity_tag = entity.get("tag", "")
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "entity_tag": entity_tag, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/catalog/entities?page[size]=1") as resp:
                return resp.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
