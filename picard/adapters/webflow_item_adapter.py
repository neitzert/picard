"""Webflow CMS item adapter -- stores chunks as collection items.

Encodes the chunk in a custom text field on a Webflow CMS collection item.
The collection must have fields: picard_name (PlainText) and picard_data (PlainText).

Requires: aiohttp, Webflow API token, site_id, collection_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "webflow-item"
_BASE = "https://api.webflow.com/v2"
_API_DOCS_URL  = "https://developers.webflow.com/data/reference"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class WebflowItemAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        site_id: str = "",
        collection_id: str = "",
    ) -> None:
        self._api_token = api_token
        self._site_id = site_id
        self._collection_id = collection_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_token}",
                "Content-Type": "application/json",
                "Accept-Version": "2.0.0",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,webflow-token", "substrate": "webflow-cms-item"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        url = f"{_BASE}/collections/{self._collection_id}/items"
        async with session.post(url, json={
            "isArchived": False,
            "isDraft": False,
            "fieldData": {
                "name": f"picard:{manifest_id}:{token}",
                "picard-data": encoded_chunk,
            },
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        item_id = data.get("id", "")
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
        url = f"{_BASE}/collections/{self._collection_id}/items/{loc['item_id']}"
        async with session.get(url) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("fieldData", {}).get("picard-data", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        url = f"{_BASE}/collections/{self._collection_id}/items/{loc['item_id']}"
        async with session.delete(url) as resp:
            return resp.status in (200, 202, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            url = f"{_BASE}/collections/{self._collection_id}/items"
            offset = 0
            limit = 100
            while True:
                async with session.get(url, params={"limit": limit, "offset": offset}) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                items = data.get("items", [])
                if not items:
                    break
                for item in items:
                    name = item.get("fieldData", {}).get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({
                                    "token": tok,
                                    "item_id": item.get("id", ""),
                                    "manifest": manifest_id,
                                }),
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
        if not self._api_token or not self._site_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/sites/{self._site_id}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
