"""Grafana organization annotation adapter -- stores chunks as annotations.

Uses the Grafana HTTP API to create organization-scoped annotations.
Distinct from any dashboard-scoped annotation adapter.

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "grafana-dashboard"
_API_DOCS_URL  = "https://grafana.com/docs/grafana/latest/developers/http_api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cc9e8abc8333f49c"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GrafanaDashboardAdapter(Adapter):

    def __init__(
        self,
        *,
        grafana_url: str = "http://localhost:3000",
        api_key: str = "",
        org_id: int = 1,
    ) -> None:
        self._base = grafana_url.rstrip("/")
        self._api_key = api_key
        self._org_id = org_id
        self._session = None

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {"Content-Type": "application/json"}
        if self._api_key:
            h["Authorization"] = f"Bearer {self._api_key}"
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
            tags={"substrate": "grafana-annotation"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        session = await self._get_session()
        payload = {
            "what": f"picard-{token}",
            "data": encoded_chunk,
            "tags": ["picard", f"token:{token}", f"manifest:{manifest_id}"],
            "isRegion": False,
        }
        async with session.post(f"{self._base}/api/annotations/graphite", json=payload) as resp:
            resp.raise_for_status()
            result = await resp.json()
        ann_id = result.get("id", 0)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": ann_id, "token": token, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        ann_id = loc["id"]
        session = await self._get_session()
        async with session.get(f"{self._base}/api/annotations/{ann_id}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data.get("data", data.get("text", ""))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        ann_id = loc["id"]
        session = await self._get_session()
        async with session.delete(f"{self._base}/api/annotations/{ann_id}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        params = {"tags": f"manifest:{manifest_id}", "limit": 1000}
        async with session.get(f"{self._base}/api/annotations", params=params) as resp:
            if resp.status != 200:
                return []
            items = await resp.json() or []
        refs = []
        for item in items:
            ann_id = item.get("id")
            what = item.get("what", "")
            if what.startswith("picard-"):
                token = what[len("picard-"):]
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"id": ann_id, "token": token, "manifest_id": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
