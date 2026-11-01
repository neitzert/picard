"""Nhost (Hasura + PostgreSQL) GraphQL adapter -- stores chunks via GraphQL mutations.

Uses Nhost's Hasura GraphQL endpoint to insert/query/delete chunk records. The
picard_chunks table must exist in the Nhost project with columns: id (uuid PK),
token (text), chunk (text), manifest_id (text).
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "nhost-graphql"
_API_DOCS_URL  = "https://docs.nhost.io/reference/graphql"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NhostGraphqlAdapter(Adapter):

    def __init__(
        self,
        *,
        graphql_url: str = "",
        admin_secret: str = "",
    ) -> None:
        self._url = graphql_url
        self._secret = admin_secret

    def _headers(self) -> dict:
        return {
            "x-hasura-admin-secret": self._secret,
            "Content-Type": "application/json",
        }

    async def _gql(self, query: str, variables: dict) -> dict:
        import aiohttp
        body = {"query": query, "variables": variables}
        async with aiohttp.ClientSession() as s:
            async with s.post(self._url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
                return await r.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "nhost-hasura", "edge": "serverless"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        q = """
        mutation InsertChunk($token: String!, $chunk: String!, $manifest_id: String!) {
            insert_picard_chunks_one(object: {token: $token, chunk: $chunk, manifest_id: $manifest_id}) {
                id
            }
        }
        """
        data = await self._gql(q, {"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id})
        row_id = data["data"]["insert_picard_chunks_one"]["id"]
        loc = json.dumps({"token": token, "id": row_id})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        q = """
        query GetChunk($token: String!) {
            picard_chunks(where: {token: {_eq: $token}}, limit: 1) {
                chunk
            }
        }
        """
        data = await self._gql(q, {"token": loc["token"]})
        rows = data["data"]["picard_chunks"]
        if not rows:
            raise KeyError(f"chunk {loc['token']} not found")
        return rows[0]["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        q = """
        mutation DeleteChunk($token: String!) {
            delete_picard_chunks(where: {token: {_eq: $token}}) {
                affected_rows
            }
        }
        """
        data = await self._gql(q, {"token": loc["token"]})
        return data["data"]["delete_picard_chunks"]["affected_rows"] > 0

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        q = """
        query ListChunks($manifest_id: String!) {
            picard_chunks(where: {manifest_id: {_eq: $manifest_id}}) {
                id
                token
            }
        }
        """
        data = await self._gql(q, {"manifest_id": manifest_id})
        rows = data["data"]["picard_chunks"]
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": r["token"], "id": r["id"]}),
            )
            for r in rows
        ]

    async def health_check(self) -> bool:
        if not self._url or not self._secret:
            return False
        try:
            q = "query { __typename }"
            data = await self._gql(q, {})
            return "data" in data
        except Exception:
            return False
