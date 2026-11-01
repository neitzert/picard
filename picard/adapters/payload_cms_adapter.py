"""Payload CMS adapter -- stores chunks as collection items via the REST API.

Payload CMS is open-source and self-hostable. It auto-generates a REST API
from your schema. The collection must expose chunk, manifest_id, and token fields.

Requires: aiohttp, Payload URL, API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "payload-cms"
_API_DOCS_URL  = "https://payloadcms.com/docs"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2d1c3e70bb094c79"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class PayloadCmsAdapter(Adapter):

    def __init__(
        self,
        *,
        api_url: str = "",
        api_key: str = "",
        collection_slug: str = "picard-chunks",
    ) -> None:
        self._api_url = api_url.rstrip("/")
        self._api_key = api_key
        self._collection_slug = collection_slug
        self._reg: dict[str, str] = {}
        self._session = None

    def _coll_url(self) -> str:
        return f"{self._api_url}/api/{self._collection_slug}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"users API-Key {self._api_key}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=262144,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"requires": "aiohttp,payload-api-key", "substrate": "payload-cms-collection",
                  "self-hostable": "true"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._coll_url(), json={
            "token": token,
            "chunk": encoded_chunk,
            "manifestId": manifest_id,
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        item_id = data.get("doc", {}).get("id") or data.get("id", "")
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
        async with session.get(f"{self._coll_url()}/{loc['item_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("chunk", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._coll_url()}/{loc['item_id']}") as resp:
            return resp.status in (200, 202, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    self._coll_url(),
                    params={"where[manifestId][equals]": manifest_id, "page": page, "limit": 100},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                docs = data.get("docs", [])
                if not docs:
                    break
                for doc in docs:
                    tok = doc.get("token", "")
                    if tok and tok not in seen:
                        seen.add(tok)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({
                                "token": tok,
                                "item_id": doc.get("id", ""),
                                "manifest": manifest_id,
                            }),
                        ))
                if not data.get("hasNextPage"):
                    break
                page += 1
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
        if not self._api_url or not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._api_url}/api/globals") as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
