"""OpenSea NFT item description adapter -- stores chunks in NFT description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://api.opensea.io/v2"
_API_DOCS_URL  = "https://docs.opensea.io/reference/api-overview"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


class OpenseaItemDescriptionAdapter(Adapter):
    """Store chunks in OpenSea NFT item description via the API."""

    NAME = "opensea-item-desc"

    def __init__(self, opensea_api_key: str = "", chain: str = "ethereum") -> None:
        self._api_key = opensea_api_key
        self._chain = chain
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"protocol": "opensea", "field": "nft.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._ensure_session()
        headers = {"X-API-KEY": self._api_key, "Content-Type": "application/json"}
        payload = {"description": encoded_chunk}
        async with session.post(f"{_API}/collections/picard-storage/nfts", json=payload, headers=headers) as resp:
            data = await resp.json()
        nft_id = data.get("nft", {}).get("identifier", "")
        if not nft_id:
            raise RuntimeError(f"OpenSea NFT creation failed: {data}")
        loc = json.dumps({"chain": self._chain, "identifier": nft_id})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        session = await self._ensure_session()
        headers = {"X-API-KEY": self._api_key}
        url = f"{_API}/chain/{data['chain']}/contract/picard-storage/nfts/{data['identifier']}"
        async with session.get(url, headers=headers) as resp:
            result = await resp.json()
        return result.get("nft", {}).get("description", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            headers = {"X-API-KEY": self._api_key}
            async with session.get(f"{_API}/collections/picard-storage", headers=headers) as resp:
                return resp.status < 500
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
