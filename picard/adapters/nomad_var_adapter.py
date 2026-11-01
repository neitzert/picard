"""Nomad Variables adapter -- stores chunks in HashiCorp Nomad Variables API.

Each write_chunk PUTs the encoded chunk at path picard/<manifest>/<token>.
Requires a running Nomad agent (v1.4+).

Requires: aiohttp
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "nomad-var"
_API_DOCS_URL  = "https://developer.hashicorp.com/nomad/api-docs/variables"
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


class NomadVarAdapter(Adapter):

    def __init__(
        self,
        *,
        nomad_url: str = "http://localhost:4646",
        token: str = "",
        namespace: str = "default",
    ) -> None:
        self._base = nomad_url.rstrip("/")
        self._token = token
        self._namespace = namespace
        self._session = None

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {"Content-Type": "application/json"}
        if self._token:
            h["X-Nomad-Token"] = self._token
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
            tags={"substrate": "nomad-variables"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        token = uuid.uuid4().hex
        path = f"picard/{manifest_id}/{token}"
        session = await self._get_session()
        url = f"{self._base}/v1/var/{path}?namespace={self._namespace}"
        payload = {"Path": path, "Items": {"chunk": encoded_chunk}}
        async with session.put(url, json=payload) as resp:
            resp.raise_for_status()
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": path}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        path = loc["path"]
        session = await self._get_session()
        url = f"{self._base}/v1/var/{path}?namespace={self._namespace}"
        async with session.get(url) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["Items"]["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = loc["path"]
        session = await self._get_session()
        url = f"{self._base}/v1/var/{path}?namespace={self._namespace}"
        async with session.delete(url) as resp:
            return resp.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        url = f"{self._base}/v1/vars?prefix=picard/{manifest_id}/&namespace={self._namespace}"
        async with session.get(url) as resp:
            if resp.status == 404:
                return []
            resp.raise_for_status()
            items = await resp.json() or []
        refs = []
        for item in items:
            path = item.get("Path", "")
            var_url = f"{self._base}/v1/var/{path}?namespace={self._namespace}"
            async with session.get(var_url) as vresp:
                if vresp.status != 200:
                    continue
                vdata = await vresp.json()
                chunk = vdata.get("Items", {}).get("chunk", "")
                mid = _manifest_id_from_chunk(chunk)
                if mid == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": path})))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/v1/status/leader") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
