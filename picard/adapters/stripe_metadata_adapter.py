"""Stripe object metadata adapter -- stores chunks in Stripe resource metadata fields.

Requires: aiohttp, Stripe API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "stripe-metadata"
_API_DOCS_URL  = "https://stripe.com/docs/api"
_API_VERSION   = "2024-12-18"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3a83e745de382d96"
_AUTH_TYPE     = "bearer"
_STRIPE_BASE = "https://api.stripe.com/v1"


class StripeMetadataAdapter(Adapter):
    def __init__(self, api_key: str, resource_type: str = "customers") -> None:
        self._api_key = api_key
        self._resource_type = resource_type
        self._store: dict[str, str] = {}  # token -> resource_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=500,  # Stripe metadata value limit is 500 chars
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "stripe-metadata", "category": "ecommerce"},
        )

    def _auth(self):
        return aiohttp.BasicAuth(self._api_key, "")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = str(uuid.uuid4()).replace("-", "")[:16]
        manifest_id = ""
        try:
            from picard.chunker import Chunk
            manifest_id = Chunk.decode(encoded_chunk).manifest_id
        except Exception:
            pass

        data = {
            f"metadata[picard_{token}]": encoded_chunk[:500],
            "metadata[picard_manifest]": manifest_id,
            "description": f"picard-{token}",
        }
        if self._resource_type == "customers":
            data["email"] = f"picard-{token}@picard.invalid"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{_STRIPE_BASE}/{self._resource_type}",
                data=data,
                auth=self._auth(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                resource_id = body["id"]

        self._store[token] = resource_id
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "resource_id": resource_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{_STRIPE_BASE}/{self._resource_type}/{loc['resource_id']}",
                auth=self._auth(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                return body["metadata"][f"picard_{loc['token']}"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as session:
                async with session.delete(
                    f"{_STRIPE_BASE}/{self._resource_type}/{loc['resource_id']}",
                    auth=self._auth(),
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    return resp.status < 400
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{_STRIPE_BASE}/{self._resource_type}",
                params={"limit": 100},
                auth=self._auth(),
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                resp.raise_for_status()
                body = await resp.json()
                for item in body.get("data", []):
                    meta = item.get("metadata", {})
                    if meta.get("picard_manifest") == manifest_id:
                        for key in meta:
                            if key.startswith("picard_") and key != "picard_manifest":
                                token = key[len("picard_"):]
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": token, "resource_id": item["id"]}),
                                ))
        return refs

    async def health_check(self) -> bool:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{_STRIPE_BASE}/balance",
                    auth=self._auth(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    return resp.status < 500
        except Exception:
            return False
