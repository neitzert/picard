"""Bunny.net storage zone adapter -- stores chunks as objects in Bunny.net storage zones."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "bunnycdn-storage"
_API_BASE = "https://storage.bunnycdn.com"
_API_DOCS_URL  = "https://docs.bunny.net/reference/storage-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class BunnyCDNStorageAdapter(Adapter):
    """Scatter chunks into Bunny.net storage zone files."""

    def __init__(
        self,
        storage_zone: str = "",
        api_key: str = "",
        *,
        region: str = "",
        max_chunk_bytes: int = 268435456,
    ) -> None:
        self._storage_zone = storage_zone
        self._api_key = api_key
        host = f"{region}.storage.bunnycdn.com" if region else "storage.bunnycdn.com"
        self._base = f"https://{host}"
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "cloud-storage", "platform": "bunnycdn"},
        )

    def _headers(self) -> dict[str, str]:
        return {"AccessKey": self._api_key, "Content-Type": "application/octet-stream"}

    def _key(self, chunk_id: str) -> str:
        return f"picard/{chunk_id[:2]}/{chunk_id}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        chunk_id = uuid.uuid4().hex
        key = self._key(chunk_id)
        async with session.put(
            f"{self._base}/{self._storage_zone}/{key}",
            headers=self._headers(),
            data=encoded_chunk.encode("utf-8"),
        ) as resp:
            resp.raise_for_status()
        loc = json.dumps({"key": key, "zone": self._storage_zone})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        loc = json.loads(ref.location)
        async with session.get(
            f"{self._base}/{loc['zone']}/{loc['key']}",
            headers={"AccessKey": self._api_key},
        ) as resp:
            resp.raise_for_status()
            raw = await resp.read()
            return raw if isinstance(raw, str) else raw.decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        session = await self._get_session()
        loc = json.loads(ref.location)
        try:
            async with session.delete(
                f"{self._base}/{loc['zone']}/{loc['key']}",
                headers={"AccessKey": self._api_key},
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        try:
            async with session.get(
                f"{self._base}/{self._storage_zone}/picard/",
                headers={"AccessKey": self._api_key},
            ) as resp:
                if resp.status == 200:
                    items = await resp.json()
                    for item in items:
                        key = item.get("ObjectName", "")
                        sub_items = []
                        if item.get("IsDirectory"):
                            async with session.get(
                                f"{self._base}/{self._storage_zone}/picard/{key}/",
                                headers={"AccessKey": self._api_key},
                            ) as resp2:
                                if resp2.status == 200:
                                    sub_items = await resp2.json()
                        else:
                            sub_items = [item]
                        for obj in sub_items:
                            obj_key = f"picard/{key}/{obj.get('ObjectName', '')}" if item.get("IsDirectory") else f"picard/{obj.get('ObjectName', '')}"
                            full_key = obj_key
                            async with session.get(
                                f"{self._base}/{self._storage_zone}/{full_key}",
                                headers={"AccessKey": self._api_key},
                            ) as resp3:
                                if resp3.status == 200:
                                    content = (await resp3.read()).decode("utf-8", errors="replace")
                                    if manifest_id in content:
                                        refs.append(StoredChunkRef(
                                            adapter_name=_ADAPTER_NAME,
                                            location=json.dumps({"key": full_key, "zone": self._storage_zone}),
                                        ))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base}/{self._storage_zone}/",
                headers={"AccessKey": self._api_key},
            ) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False
