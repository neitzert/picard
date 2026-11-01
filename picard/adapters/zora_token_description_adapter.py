"""Zora token description adapter -- stores chunks in Zora token metadata description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ZORA_API      = "https://api.zora.co/graphql"
_API_DOCS_URL  = "https://docs.zora.co/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f62096975fd1dcfd"
_AUTH_TYPE     = "api-key"


class ZoraTokenDescriptionAdapter(Adapter):
    """Store chunks as Zora token metadata description via the Zora API."""

    NAME = "zora-token-desc"

    def __init__(self, zora_api_key: str = "") -> None:
        self._api_key = zora_api_key
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"protocol": "zora", "field": "token.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._ensure_session()
        headers = {"X-API-KEY": self._api_key}
        mutation = """
        mutation CreateToken($input: CreateTokenInput!) {
          createToken(input: $input) { token { tokenId } }
        }
        """
        variables = {"input": {"collectionAddress": "0x", "description": encoded_chunk}}
        async with session.post(_ZORA_API, json={"query": mutation, "variables": variables}, headers=headers) as resp:
            data = await resp.json()
        token_id = data.get("data", {}).get("createToken", {}).get("token", {}).get("tokenId", "")
        if not token_id:
            raise RuntimeError(f"Zora token creation failed: {data}")
        return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"token_id": token_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        session = await self._ensure_session()
        headers = {"X-API-KEY": self._api_key}
        query = "query Token($id: String!) { token(id: $id) { description } }"
        async with session.post(_ZORA_API, json={"query": query, "variables": {"id": data["token_id"]}}, headers=headers) as resp:
            result = await resp.json()
        return result["data"]["token"]["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.post(_ZORA_API, json={"query": "{ __typename }"}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
