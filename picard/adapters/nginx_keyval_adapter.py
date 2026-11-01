"""NGINX Plus keyval adapter -- stores chunks in an NGINX Plus keyval zone.

Requires NGINX Plus with the keyval module and an HTTP API enabled.
The keyval zone must be defined in nginx.conf:
  keyval_zone zone=picard:10m;
  keyval $request_uri $picard_val zone=picard;

Requires: aiohttp, NGINX Plus
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nginx-keyval"
_API_DOCS_URL  = "https://nginx.org/en/docs/"
_API_VERSION   = "1.26"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:5fe7c76144b90291"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NginxKeyvalAdapter(Adapter):

    def __init__(
        self,
        *,
        nginx_url: str = "http://localhost:8080",
        zone_name: str = "picard",
        api_version: int = 7,
    ) -> None:
        self._base = f"{nginx_url.rstrip('/')}/api/{api_version}/http/keyvals/{zone_name}"
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "nginx-keyval"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        key = f"picard-{token}"
        session = await self._get_session()
        payload = {key: json.dumps({"chunk": encoded_chunk, "manifest_id": manifest_id})}
        async with session.patch(self._base, json=payload) as resp:
            resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"key": key, "manifest_id": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        key = loc["key"]
        session = await self._get_session()
        async with session.get(self._base) as resp:
            resp.raise_for_status()
            data = await resp.json()
        raw = data.get(key)
        if raw is None:
            raise KeyError(f"chunk not found: {key}")
        return json.loads(raw)["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        key = loc["key"]
        session = await self._get_session()
        payload = {key: None}
        async with session.patch(self._base, json=payload) as resp:
            return resp.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        async with session.get(self._base) as resp:
            if resp.status != 200:
                return []
            data = await resp.json()
        refs = []
        for key, raw in data.items():
            if not key.startswith("picard-"):
                continue
            try:
                obj = json.loads(raw)
                if obj.get("manifest_id") == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"key": key, "manifest_id": manifest_id})))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(self._base) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
