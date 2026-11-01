"""Backstage Catalog adapter -- stores chunks as Backstage catalog entity annotations.

Uses the Backstage REST API to create catalog entities with chunk data
in their metadata annotations.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "backstage-catalog"
_API_DOCS_URL  = "https://backstage.io/docs/features/software-catalog/software-catalog-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5e85f3e5b6cfcd63"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BackstageCatalogAdapter(Adapter):

    def __init__(
        self,
        *,
        backstage_url: str = "http://localhost:7007",
        auth_token: str = "",
    ) -> None:
        self._base = backstage_url.rstrip("/")
        self._token = auth_token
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
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            tags={"substrate": "backstage-catalog"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        entity = {
            "apiVersion": "backstage.io/v1alpha1",
            "kind": "Component",
            "metadata": {
                "name": f"picard-{token}",
                "namespace": "default",
                "annotations": {
                    "picard/chunk": encoded_chunk,
                    "picard/manifest-id": manifest_id,
                    "picard/token": token,
                },
            },
            "spec": {"type": "service", "lifecycle": "experimental", "owner": "picard"},
        }
        session = await self._get_session()
        async with session.post(f"{self._base}/api/catalog/entities", json=entity) as resp:
            resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        session = await self._get_session()
        url = f"{self._base}/api/catalog/entities/by-name/component/default/picard-{token}"
        async with session.get(url) as resp:
            resp.raise_for_status()
            entity = await resp.json()
        return entity["metadata"]["annotations"]["picard/chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        session = await self._get_session()
        url = f"{self._base}/api/catalog/entities/by-name/component/default/picard-{token}"
        async with session.get(url) as resp:
            if resp.status == 404:
                return False
            resp.raise_for_status()
            entity = await resp.json()
        uid = entity.get("metadata", {}).get("uid", "")
        if uid:
            async with session.delete(f"{self._base}/api/catalog/entities/by-uid/{uid}") as resp:
                return resp.status in (200, 204)
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        url = f"{self._base}/api/catalog/entities?filter=kind=component,metadata.annotations.picard%2Fmanifest-id={manifest_id}"
        async with session.get(url) as resp:
            if resp.status != 200:
                return []
            entities = await resp.json() or []
        refs = []
        for entity in entities:
            ann = entity.get("metadata", {}).get("annotations", {})
            token = ann.get("picard/token", "")
            if token:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/catalog/entities?limit=1") as resp:
                return resp.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
