"""Square Catalog item adapter -- stores chunks in Square Catalog item notes.

Requires: aiohttp, Square access token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "square-catalog"
_API_DOCS_URL  = "https://developer.squareup.com/reference/square"
_API_VERSION   = "2024-11-20"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cfa63b689fbe1177"
_AUTH_TYPE     = "bearer"
_SQUARE_BASE = "https://connect.squareup.com/v2"


class SquareCatalogAdapter(Adapter):
    def __init__(self, access_token: str) -> None:
        self._access_token = access_token
        self._store: dict[str, str] = {}  # token -> catalog_object_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "square-catalog", "category": "ecommerce"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._access_token}",
            "Square-Version": "2024-01-18",
            "Content-Type": "application/json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        idempotency_key = str(uuid.uuid4())
        data = {
            "idempotency_key": idempotency_key,
            "object": {
                "type": "ITEM",
                "id": f"#picard-{token}",
                "item_data": {
                    "name": f"picard-{token}",
                    "description": encoded_chunk,
                    "label_color": "593C00",
                    "variations": [{
                        "type": "ITEM_VARIATION",
                        "id": f"#var-{token}",
                        "item_variation_data": {
                            "name": f"picard_manifest_{manifest_id}",
                            "pricing_type": "FIXED_PRICING",
                            "price_money": {"amount": 0, "currency": "USD"},
                        },
                    }],
                },
            },
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{_SQUARE_BASE}/catalog/object",
                json=data,
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                catalog_id = body["catalog_object"]["id"]

        self._store[token] = catalog_id
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "catalog_id": catalog_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{_SQUARE_BASE}/catalog/object/{loc['catalog_id']}",
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                return body["object"]["item_data"]["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(
                    f"{_SQUARE_BASE}/catalog/object/{loc['catalog_id']}",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status < 400
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{_SQUARE_BASE}/catalog/search",
                json={"object_types": ["ITEM"], "query": {"prefix_query": {"attribute_name": "name", "attribute_prefix": "picard-"}}},
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status >= 400:
                    return refs
                body = await resp.json()
                for item in body.get("objects", []):
                    variations = item.get("item_data", {}).get("variations", [])
                    for var in variations:
                        var_name = var.get("item_variation_data", {}).get("name", "")
                        if var_name == f"picard_manifest_{manifest_id}":
                            token = item["item_data"]["name"].replace("picard-", "", 1)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": token, "catalog_id": item["id"]}),
                            ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{_SQUARE_BASE}/catalog/list",
                    params={"types": "ITEM", "limit": 1},
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
