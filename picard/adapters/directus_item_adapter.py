"""Directus item adapter -- stores chunks as items in a Directus collection.

The collection must have fields: picard_name (string), picard_data (text).
Directus is open source and self-hostable.

Requires: aiohttp, a static API token, base URL, collection name.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "directus-item"
_API_DOCS_URL  = "https://docs.directus.io/reference/items/"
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


class DirectusItemAdapter(Adapter):

    def __init__(
        self,
        *,
        base_url: str = "",
        static_token: str = "",
        collection: str = "picard_chunks",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._static_token = static_token
        self._collection = collection
        self._reg: dict[str, str] = {}
        self._session = None

    def _items_url(self) -> str:
        return f"{self._base_url}/items/{self._collection}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._static_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1048576,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"requires": "aiohttp,directus-token", "substrate": "directus-collection-item",
                  "self-hostable": "true"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._items_url(), json={
            "picard_name": f"picard:{manifest_id}:{token}",
            "picard_data": encoded_chunk,
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        item_id = data["data"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "item_id": item_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._items_url()}/{loc['item_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["data"]["picard_data"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._items_url()}/{loc['item_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            offset = 0
            limit = 100
            while True:
                async with session.get(
                    self._items_url(),
                    params={
                        "filter[picard_name][_starts_with]": prefix,
                        "limit": str(limit),
                        "offset": str(offset),
                        "fields": "id,picard_name",
                    },
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                items = data.get("data", [])
                if not items:
                    break
                for item in items:
                    name = item.get("picard_name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "item_id": item["id"],
                                                      "manifest": manifest_id}),
                            ))
                if len(items) < limit:
                    break
                offset += limit
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "item_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._base_url or not self._static_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/server/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
