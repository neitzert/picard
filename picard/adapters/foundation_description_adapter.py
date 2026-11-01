"""Foundation artwork description adapter -- stores chunks in Foundation NFT description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://api.foundation.app/graphql"
_API_DOCS_URL  = "https://docs.foundation.app/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class FoundationDescriptionAdapter(Adapter):
    """Store chunks as Foundation artwork description."""

    NAME = "foundation-desc"

    def __init__(self, foundation_token: str = "") -> None:
        self._token = foundation_token
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"protocol": "foundation", "field": "artwork.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._ensure_session()
        headers = {"Authorization": f"Bearer {self._token}"}
        mutation = """
        mutation MintNFT($input: MintInput!) {
          mintNFT(input: $input) { nft { tokenId } }
        }
        """
        async with session.post(_API, json={"query": mutation, "variables": {"input": {"description": encoded_chunk}}}, headers=headers) as resp:
            data = await resp.json()
        token_id = data.get("data", {}).get("mintNFT", {}).get("nft", {}).get("tokenId", "")
        if not token_id:
            raise RuntimeError(f"Foundation mint failed: {data}")
        return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"token_id": token_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        session = await self._ensure_session()
        headers = {"Authorization": f"Bearer {self._token}"}
        query = "query NFT($id: String!) { nft(id: $id) { description } }"
        async with session.post(_API, json={"query": query, "variables": {"id": data["token_id"]}}, headers=headers) as resp:
            result = await resp.json()
        return result["data"]["nft"]["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.post(_API, json={"query": "{ __typename }"}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
