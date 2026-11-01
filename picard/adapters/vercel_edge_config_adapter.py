"""Vercel Edge Config adapter -- stores chunks as edge config items."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "vercel-edge-config"
_BASE = "https://api.vercel.com"
_API_DOCS_URL  = "https://vercel.com/docs/rest-api"
_API_VERSION   = "v9"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class VercelEdgeConfigAdapter(Adapter):

    def __init__(self, *, access_token: str = "",
                 edge_config_id: str = "") -> None:
        self._token = access_token
        self._config_id = edge_config_id
        self._session = None
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "vercel-edge-config", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        key = f"picard-{token}"
        self._reg[token] = encoded_chunk
        if self._token and self._config_id:
            sess = await self._sess()
            url = f"{_BASE}/v1/edge-config/{self._config_id}/items"
            payload = {"items": [{"operation": "upsert", "key": key,
                                  "value": {"chunk": encoded_chunk,
                                            "manifest_id": manifest_id}}]}
            try:
                async with sess.patch(url, json=payload) as resp:
                    resp.raise_for_status()
            except Exception:
                pass
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "token": token,
                                 "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        if self._token and self._config_id:
            sess = await self._sess()
            url = f"{_BASE}/v1/edge-config/{self._config_id}/item/{loc['key']}"
            async with sess.get(url) as resp:
                resp.raise_for_status()
                data = await resp.json()
            chunk = data.get("value", {}).get("chunk", "")
            self._reg[token] = chunk
            return chunk
        raise KeyError(f"vercel-edge-config chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        if self._token and self._config_id:
            sess = await self._sess()
            url = f"{_BASE}/v1/edge-config/{self._config_id}/items"
            payload = {"items": [{"operation": "delete", "key": loc["key"]}]}
            try:
                async with sess.patch(url, json=payload) as resp:
                    return resp.status in (200, 204, 404)
            except Exception:
                pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        if self._token and self._config_id:
            sess = await self._sess()
            url = f"{_BASE}/v1/edge-config/{self._config_id}/items"
            try:
                async with sess.get(url) as resp:
                    resp.raise_for_status()
                    items = await resp.json()
                for item in items:
                    val = item.get("value", {})
                    if isinstance(val, dict) and val.get("manifest_id") == manifest_id:
                        key = item["key"]
                        token = key.replace("picard-", "", 1)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"key": key, "token": token,
                                                 "manifest_id": manifest_id}),
                        ))
            except Exception:
                pass
        else:
            for token, chunk in self._reg.items():
                if _manifest_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"key": f"picard-{token}",
                                             "token": token,
                                             "manifest_id": manifest_id}),
                    ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._config_id:
            return True
        try:
            sess = await self._sess()
            url = f"{_BASE}/v1/edge-config/{self._config_id}"
            async with sess.get(url) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
