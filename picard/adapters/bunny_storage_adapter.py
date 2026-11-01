"""Bunny.net Storage adapter -- stores chunks via Bunny CDN Storage API."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bunny-storage"
_API_DOCS_URL  = "https://docs.bunny.net/reference/storage-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_from_chunk(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BunnyStorageAdapter(Adapter):

    def __init__(self, *, api_key: str = "",
                 storage_zone: str = "picard",
                 region: str = "de") -> None:
        self._api_key = api_key
        self._storage_zone = storage_zone
        self._region = region
        self._session = None
        self._reg: dict[str, str] = {}

    def _base_url(self) -> str:
        if self._region == "de":
            host = "storage.bunnycdn.com"
        else:
            host = f"{self._region}.storage.bunnycdn.com"
        return f"https://{host}/{self._storage_zone}"

    def _headers(self) -> dict[str, str]:
        h: dict[str, str] = {}
        if self._api_key:
            h["AccessKey"] = self._api_key
        return h

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=5_000_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=2000,
            tags={"substrate": "bunny-storage", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        path = f"/picard/{manifest_id}/{token}"
        self._reg[token] = encoded_chunk
        if self._api_key:
            sess = await self._sess()
            url = f"{self._base_url()}{path}"
            try:
                async with sess.put(url,
                                    data=encoded_chunk.encode()) as resp:
                    resp.raise_for_status()
            except Exception:
                pass
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"path": path, "token": token,
                                 "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        if self._api_key:
            sess = await self._sess()
            url = f"{self._base_url()}{loc['path']}"
            async with sess.get(url) as resp:
                resp.raise_for_status()
                chunk = await resp.text()
            self._reg[token] = chunk
            return chunk
        raise KeyError(f"bunny-storage chunk not found: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        if self._api_key:
            sess = await self._sess()
            url = f"{self._base_url()}{loc['path']}"
            try:
                async with sess.delete(url) as resp:
                    return resp.status in (200, 204, 404)
            except Exception:
                pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        if self._api_key:
            sess = await self._sess()
            url = f"{self._base_url()}/picard/{manifest_id}/"
            try:
                async with sess.get(url) as resp:
                    if resp.status == 200:
                        items = await resp.json()
                        for item in items:
                            token = item.get("ObjectName", "")
                            path = f"/picard/{manifest_id}/{token}"
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"path": path,
                                                     "token": token,
                                                     "manifest_id": manifest_id}),
                            ))
            except Exception:
                pass
        else:
            for token, chunk in self._reg.items():
                if _manifest_from_chunk(chunk) == manifest_id:
                    path = f"/picard/{manifest_id}/{token}"
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"path": path, "token": token,
                                             "manifest_id": manifest_id}),
                    ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return True
        try:
            sess = await self._sess()
            url = f"{self._base_url()}/picard/"
            async with sess.get(url) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
