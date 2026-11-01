"""Shopify metafield adapter -- stores chunks as Shopify shop metafields.

Each write_chunk creates a shop-level metafield with the encoded chunk
as the value (type: single_line_text_field or json).

Requires: aiohttp, Shopify store domain, Admin API access token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "shopify-metafield"
_API_VER       = "2024-01"
_API_DOCS_URL  = "https://shopify.dev/docs/api/admin-rest"
_API_VERSION   = "2024-10"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:486e04ace14f4822"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ShopifyMetafieldAdapter(Adapter):

    def __init__(self, *, store_domain: str = "", access_token: str = "") -> None:
        self._store_domain = store_domain
        self._base = f"https://{store_domain}/admin/api/{_API_VER}"
        self._token = access_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "X-Shopify-Access-Token": self._token,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=40,
            tags={"requires": "shopify-access-token,store-domain",
                  "substrate": "shopify-shop-metafield"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {"metafield": {
            "namespace": "picard",
            "key": token,
            "value": encoded_chunk,
            "type": "single_line_text_field",
        }}
        async with session.post(f"{self._base}/metafields.json",
                                json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        mf_id = data["metafield"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "mf_id": mf_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
                f"{self._base}/metafields/{loc['mf_id']}.json") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["metafield"]["value"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
                f"{self._base}/metafields/{loc['mf_id']}.json") as resp:
            return resp.status in (200, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._token or not self._store_domain:
            return []
        session = await self._get_session()
        refs = []
        url = f"{self._base}/metafields.json?namespace=picard&limit=250"
        while url:
            async with session.get(url) as resp:
                if resp.status != 200:
                    break
                data = await resp.json()
                link = resp.headers.get("Link", "")
            for mf in data.get("metafields", []):
                value = mf.get("value", "")
                if _manifest_id_from_chunk(value) == manifest_id:
                    token = mf.get("key", "")
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                              "mf_id": mf["id"],
                                              "manifest": manifest_id}),
                    ))
            url = None
            for part in link.split(","):
                if 'rel="next"' in part:
                    url = part.split(";")[0].strip().strip("<>")
                    break
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._store_domain:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/shop.json") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
