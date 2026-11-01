"""OBJKT Tezos NFT description adapter -- stores chunks in token description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://data.objkt.com/v3/graphql"
_API_DOCS_URL  = "https://docs.objkt.com/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class ObjktDescriptionAdapter(Adapter):
    """Store chunks as OBJKT (Tezos NFT) token description."""

    NAME = "objkt-desc"

    def __init__(self) -> None:
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"protocol": "objkt", "chain": "tezos", "field": "token.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"description": encoded_chunk}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        if "description" in data:
            return data["description"]
        session = await self._ensure_session()
        query = "query Token($id: String!) { token(where: {pk: {_eq: $id}}) { description } }"
        async with session.post(_API, json={"query": query, "variables": {"id": data["pk"]}}) as resp:
            result = await resp.json()
        return result["data"]["token"][0]["description"]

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
