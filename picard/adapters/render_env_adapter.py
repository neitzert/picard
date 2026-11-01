"""Render.com environment variable adapter -- stores chunks as service env vars.

Uses the Render REST API v1 to create/read/delete environment variables
on a Render service. Env var values are readable (not masked).

Requires: aiohttp
Env: RENDER_API_KEY, RENDER_SERVICE_ID
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://api.render.com/v1"
_NAME          = "render-env"
_API_DOCS_URL  = "https://api-docs.render.com/reference/introduction"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class RenderEnvAdapter(Adapter):
    """Scatter chunks as Render service environment variables."""

    def __init__(
        self,
        api_key: str = "",
        service_id: str = "",
    ) -> None:
        self._key = api_key or os.environ.get("RENDER_API_KEY", "")
        self._service = service_id or os.environ.get("RENDER_SERVICE_ID", "")
        self._session = None

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _env_url(self, env_id: str = "") -> str:
        base = f"{_API}/services/{self._service}/env-vars"
        return f"{base}/{env_id}" if env_id else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,render-api-key", "substrate": "render-env"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8]}_{uuid.uuid4().hex[:8]}"
        sess = await self._sess()
        async with sess.put(
            self._env_url(), json=[{"key": key, "value": encoded_chunk}]
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        env_id = data[0].get("envVar", {}).get("id", key) if isinstance(data, list) else key
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"id": env_id, "key": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._env_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        for item in data if isinstance(data, list) else []:
            ev = item.get("envVar", item)
            if ev.get("key") == loc["key"]:
                return ev["value"]
        raise KeyError(f"Env var {loc['key']} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._env_url(loc["id"])) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8]}_"
        sess = await self._sess()
        async with sess.get(self._env_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for item in data if isinstance(data, list) else []:
            ev = item.get("envVar", item)
            if ev.get("key", "").startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({
                        "id": ev.get("id", ""),
                        "key": ev["key"],
                        "manifest": manifest_id,
                    }),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._key or not self._service:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{_API}/services/{self._service}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
