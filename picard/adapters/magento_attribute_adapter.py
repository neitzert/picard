"""Magento 2 product custom attribute adapter -- stores chunks in Magento product attributes.

Requires: aiohttp, Magento admin token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "magento-attribute"
_API_DOCS_URL  = "https://developer.adobe.com/commerce/webapi/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b49db4a2373de154"
_AUTH_TYPE     = "bearer"


class MagentoAttributeAdapter(Adapter):
    def __init__(self, base_url: str, admin_token: str) -> None:
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {admin_token}",
            "Content-Type": "application/json",
        }
        self._store: dict[str, str] = {}  # token -> sku

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "magento-attribute", "category": "ecommerce"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        sku = f"picard-{token}"
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        data = {
            "product": {
                "sku": sku,
                "name": sku,
                "price": 0,
                "status": 2,  # disabled
                "type_id": "simple",
                "attribute_set_id": 4,
                "custom_attributes": [
                    {"attribute_code": f"picard_{token}", "value": encoded_chunk},
                    {"attribute_code": "picard_manifest", "value": manifest_id},
                ],
            }
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self._base_url}/rest/V1/products",
                json=data,
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                resp.raise_for_status()

        self._store[token] = sku
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "sku": sku}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._base_url}/rest/V1/products/{loc['sku']}",
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                key = f"picard_{loc['token']}"
                for attr in body.get("custom_attributes", []):
                    if attr["attribute_code"] == key:
                        return attr["value"]
        raise KeyError(f"Chunk not found: {loc['token']}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(
                    f"{self._base_url}/rest/V1/products/{loc['sku']}",
                    headers=self._headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status < 400
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self._base_url}/rest/V1/products",
                params={"searchCriteria[filter_groups][0][filters][0][field]": "name",
                        "searchCriteria[filter_groups][0][filters][0][value]": "picard-%",
                        "searchCriteria[filter_groups][0][filters][0][condition_type]": "like",
                        "searchCriteria[pageSize]": 100},
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=15),
            ) as resp:
                if resp.status >= 400:
                    return refs
                body = await resp.json()
                for item in body.get("items", []):
                    attrs = {a["attribute_code"]: a["value"] for a in item.get("custom_attributes", [])}
                    if attrs.get("picard_manifest") == manifest_id:
                        sku = item["sku"]
                        token = sku.replace("picard-", "", 1)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"token": token, "sku": sku}),
                        ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{self._base_url}/rest/V1/store/storeConfigs",
                    headers=self._headers,
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
