"""Port.io Service Catalog adapter -- stores chunks as Port blueprint entity properties.

Uses the Port REST API to create entities on a blueprint with chunk data
stored in entity properties.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "port-entity"
_API_DOCS_URL  = "https://docs.getport.io/api-reference/"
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


class PortEntityAdapter(Adapter):

    def __init__(
        self,
        *,
        client_id: str = "",
        client_secret: str = "",
        blueprint_id: str = "picard_chunk",
        port_url: str = "https://api.getport.io",
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._blueprint_id = blueprint_id
        self._base = port_url.rstrip("/")
        self._session = None
        self._access_token: str = ""

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _ensure_token(self) -> None:
        if self._access_token:
            return
        if not self._client_id or not self._client_secret:
            return
        session = await self._get_session()
        async with session.post(
            f"{self._base}/v1/auth/access_token",
            json={"clientId": self._client_id, "clientSecret": self._client_secret},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            self._access_token = data.get("accessToken", "")

    def _auth_headers(self) -> dict[str, str]:
        h: dict[str, str] = {"Content-Type": "application/json"}
        if self._access_token:
            h["Authorization"] = f"Bearer {self._access_token}"
        return h

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "port-io-catalog"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        await self._ensure_token()
        session = await self._get_session()
        entity = {
            "identifier": token,
            "title": f"picard-{token[:8]}",
            "properties": {
                "picard_chunk": encoded_chunk,
                "picard_manifest_id": manifest_id,
            },
            "relations": {},
        }
        async with session.post(
            f"{self._base}/v1/blueprints/{self._blueprint_id}/entities",
            json=entity,
            headers=self._auth_headers(),
        ) as resp:
            resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        await self._ensure_token()
        session = await self._get_session()
        async with session.get(
            f"{self._base}/v1/blueprints/{self._blueprint_id}/entities/{token}",
            headers=self._auth_headers(),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["entity"]["properties"]["picard_chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        await self._ensure_token()
        session = await self._get_session()
        async with session.delete(
            f"{self._base}/v1/blueprints/{self._blueprint_id}/entities/{token}",
            headers=self._auth_headers(),
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        await self._ensure_token()
        session = await self._get_session()
        params = {"property": f"picard_manifest_id={manifest_id}"}
        async with session.get(
            f"{self._base}/v1/blueprints/{self._blueprint_id}/entities",
            params=params,
            headers=self._auth_headers(),
        ) as resp:
            if resp.status != 200:
                return []
            data = await resp.json()
        refs = []
        for entity in data.get("entities", []):
            token = entity.get("identifier", "")
            if token:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._client_id:
            return False
        try:
            await self._ensure_token()
            return bool(self._access_token)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
