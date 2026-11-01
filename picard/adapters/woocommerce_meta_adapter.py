"""WooCommerce product meta adapter -- stores chunks in WooCommerce product metadata.

Requires: aiohttp, WooCommerce consumer key/secret.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "woocommerce-meta"
_API_DOCS_URL  = "https://woocommerce.github.io/woocommerce-rest-api-docs/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:c2b9a215dbbb0002"
_AUTH_TYPE     = "basic"


class WoocommerceMetaAdapter(Adapter):
    def __init__(self, url: str, consumer_key: str, consumer_secret: str) -> None:
        self._url = url.rstrip("/")
        self._auth = aiohttp.BasicAuth(consumer_key, consumer_secret)
        self._store: dict[str, str] = {}  # token -> product_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "woocommerce-meta", "category": "ecommerce"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        data = {
            "name": f"picard-{token}",
            "type": "simple",
            "status": "private",
            "meta_data": [
                {"key": f"picard_{token}", "value": encoded_chunk},
                {"key": "picard_manifest", "value": manifest_id},
            ],
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self._url}/wp-json/wc/v3/products",
                json=data,
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                product_id = str(body["id"])

        self._store[token] = product_id
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "product_id": product_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._url}/wp-json/wc/v3/products/{loc['product_id']}",
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                key = f"picard_{loc['token']}"
                for meta in body.get("meta_data", []):
                    if meta["key"] == key:
                        return meta["value"]
        raise KeyError(f"Chunk not found: {loc['token']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(
                    f"{self._url}/wp-json/wc/v3/products/{loc['product_id']}",
                    params={"force": "true"},
                    auth=self._auth,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status < 400
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._url}/wp-json/wc/v3/products",
                params={"per_page": 100, "search": "picard-"},
                auth=self._auth,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                resp.raise_for_status()
                products = await resp.json()
                for product in products:
                    metas = {m["key"]: m["value"] for m in product.get("meta_data", [])}
                    if metas.get("picard_manifest") == manifest_id:
                        for key in metas:
                            if key.startswith("picard_") and key != "picard_manifest":
                                token = key[len("picard_"):]
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": token, "product_id": str(product["id"])}),
                                ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self._url}/wp-json/wc/v3",
                    auth=self._auth,
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
