"""Paddle subscription custom_data adapter -- stores chunks in Paddle resource metadata.

Requires: aiohttp, Paddle API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "paddle-metadata"
_PADDLE_BASE   = "https://api.paddle.com"
_API_DOCS_URL  = "https://developer.paddle.com/api-reference/overview"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class PaddleMetadataAdapter(Adapter):
    def __init__(self, api_key: str) -> None:
        self._api_key = api_key
        self._store: dict[str, dict] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "paddle-metadata", "category": "ecommerce"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._api_key}",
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

        # Use Paddle Products API with custom_data
        data = {
            "name": f"picard-{token}",
            "tax_category": "standard",
            "custom_data": {
                "picard_token": token,
                "picard_chunk": encoded_chunk,
                "picard_manifest": manifest_id,
            },
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{_PADDLE_BASE}/products",
                json=data,
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                product_id = body["data"]["id"]

        self._store[token] = {"product_id": product_id, "chunk": encoded_chunk, "manifest_id": manifest_id}
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "product_id": product_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{_PADDLE_BASE}/products/{loc['product_id']}",
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                return body["data"]["custom_data"]["picard_chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.patch(
                    f"{_PADDLE_BASE}/products/{loc['product_id']}",
                    json={"status": "archived"},
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status < 400
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{_PADDLE_BASE}/products",
                params={"per_page": 50},
                headers=self._headers(),
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status >= 400:
                    return refs
                body = await resp.json()
                for item in body.get("data", []):
                    cd = item.get("custom_data") or {}
                    if cd.get("picard_manifest") == manifest_id:
                        token = cd.get("picard_token", "")
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"token": token, "product_id": item["id"]}),
                        ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{_PADDLE_BASE}/products",
                    params={"per_page": 1},
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
