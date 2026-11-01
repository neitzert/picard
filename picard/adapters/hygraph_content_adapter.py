"""Hygraph (GraphCMS) content adapter -- stores chunks as content model entries.

Uses the Hygraph Content API (GraphQL mutations). Requires a content model with
a PicardChunk type that has token, chunk, and manifestId string fields.

Requires: aiohttp, Hygraph endpoint, auth token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hygraph-content"
_API_DOCS_URL  = "https://hygraph.com/docs/api-reference"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b5bd71b54370b8ce"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HygraphContentAdapter(Adapter):

    def __init__(
        self,
        *,
        endpoint: str = "",
        auth_token: str = "",
    ) -> None:
        self._endpoint = endpoint
        self._auth_token = auth_token
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._auth_token}",
                "Content-Type": "application/json",
            })
        return self._session

    async def _gql(self, query: str, variables: dict) -> dict:
        session = await self._get_session()
        async with session.post(self._endpoint, json={"query": query, "variables": variables}) as resp:
            resp.raise_for_status()
            return await resp.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=262144,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,hygraph-token", "substrate": "hygraph-content-model"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        result = await self._gql(
            """
            mutation CreatePicardChunk($token: String!, $chunk: String!, $manifestId: String!) {
              createPicardChunk(data: {token: $token, chunk: $chunk, manifestId: $manifestId}) {
                id
              }
            }
            """,
            {"token": token, "chunk": encoded_chunk, "manifestId": manifest_id},
        )
        item_id = result.get("data", {}).get("createPicardChunk", {}).get("id", "")
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "item_id": item_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        result = await self._gql(
            """
            query GetPicardChunk($id: ID!) {
              picardChunk(where: {id: $id}) {
                chunk
              }
            }
            """,
            {"id": loc["item_id"]},
        )
        chunk = result.get("data", {}).get("picardChunk", {}).get("chunk", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            await self._gql(
                """
                mutation DeletePicardChunk($id: ID!) {
                  deletePicardChunk(where: {id: $id}) { id }
                }
                """,
                {"id": loc["item_id"]},
            )
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        try:
            result = await self._gql(
                """
                query ListPicardChunks($manifestId: String!) {
                  picardChunks(where: {manifestId: $manifestId}) {
                    id
                    token
                  }
                }
                """,
                {"manifestId": manifest_id},
            )
            for item in result.get("data", {}).get("picardChunks", []):
                tok = item.get("token", "")
                if tok and tok not in seen:
                    seen.add(tok)
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({
                            "token": tok,
                            "item_id": item.get("id", ""),
                            "manifest": manifest_id,
                        }),
                    ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "item_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._endpoint or not self._auth_token:
            return False
        try:
            result = await self._gql("{ __typename }", {})
            return "data" in result
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
