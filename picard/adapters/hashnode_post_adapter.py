"""Hashnode adapter -- stores chunks in blog post draft content."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "hashnode-post"
_API_BASE      = "https://gql.hashnode.com"
_API_DOCS_URL  = "https://apidocs.hashnode.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class HashnodePostAdapter(Adapter):
    def __init__(self, access_token: str = "", publication_id: str = "", max_chunk_bytes: int = 65536) -> None:
        self._token = access_token
        self._publication_id = publication_id
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": self._token, "Content-Type": "application/json"})
        return self._session

    async def _gql(self, query: str, variables: dict) -> dict:
        s = await self._sess()
        async with s.post(_API_BASE, json={"query": query, "variables": variables}) as r:
            r.raise_for_status()
            return await r.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "hashnode-graphql"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        data = await self._gql(
            """mutation CreateDraft($input: CreateDraftInput!) { createDraft(input: $input) { draft { id } } }""",
            {"input": {"title": f"picard-{token}", "contentMarkdown": encoded_chunk, "publicationId": self._publication_id}}
        )
        draft_id = data["data"]["createDraft"]["draft"]["id"]
        loc = json.dumps({"draft_id": draft_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        data = await self._gql(
            """query GetDraft($id: ObjectId!) { draft(id: $id) { content { markdown } } }""",
            {"id": loc["draft_id"]}
        )
        return data["data"]["draft"]["content"]["markdown"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            await self._gql(
                """mutation DeleteDraft($id: ObjectId!) { deleteDraft(id: $id) { draft { id } } }""",
                {"id": loc["draft_id"]}
            )
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        data = await self._gql(
            """query ListDrafts($publicationId: ObjectId!) { publication(id: $publicationId) { drafts(first: 50) { edges { node { id content { markdown } } } } } }""",
            {"publicationId": self._publication_id}
        )
        refs: list[StoredChunkRef] = []
        for edge in data.get("data", {}).get("publication", {}).get("drafts", {}).get("edges", []):
            node = edge.get("node", {})
            content = node.get("content", {}).get("markdown", "")
            if manifest_id in content:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"draft_id": node["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            data = await self._gql("query { me { id } }", {})
            return "data" in data
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
