"""Coinbase Commerce charge metadata adapter -- stores chunks in charge metadata.

Each write_chunk creates a Commerce charge with chunk in metadata fields.
Requires: aiohttp, Coinbase Commerce API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "coinbase-address-memo"
_BASE_URL = "https://api.commerce.coinbase.com"
_API_DOCS_URL  = "https://docs.cloud.coinbase.com/commerce/reference/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CoinbaseChargeAdapter(Adapter):

    def __init__(self, *, api_key: str = "") -> None:
        self._api_key = api_key
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            headers = {
                "X-CC-Api-Key": self._api_key,
                "X-CC-Version": "2018-03-22",
                "Content-Type": "application/json",
            }
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,coinbase-api-key", "substrate": "coinbase-commerce-charge-metadata"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "name": f"picard-{token}",
            "description": "picard storage",
            "pricing_type": "no_price",
            "metadata": {
                "picard_token": token,
                "picard_chunk": encoded_chunk,
                "picard_manifest": manifest_id,
            },
        }
        async with session.post(f"{_BASE_URL}/charges", json=payload) as resp:
            resp.raise_for_status()
            data = (await resp.json())["data"]
            charge_code = data["code"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"code": charge_code, "token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.get(f"{_BASE_URL}/charges/{loc['code']}") as resp:
            resp.raise_for_status()
            data = (await resp.json())["data"]
        return data["metadata"]["picard_chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.put(f"{_BASE_URL}/charges/{loc['code']}/cancel") as resp:
            return resp.status in (200, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        async with session.get(f"{_BASE_URL}/charges?limit=100") as resp:
            if resp.status != 200:
                return []
            charges = (await resp.json()).get("data", [])
        refs = []
        for charge in charges:
            meta = charge.get("metadata", {})
            if meta.get("picard_manifest") == manifest_id:
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"code": charge["code"], "token": meta.get("picard_token", "")}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE_URL}/charges?limit=1") as resp:
                return resp.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
