"""Caisy CMS adapter -- stores chunks as document entries via GraphQL.

Caisy is a cloud-first headless CMS with a GraphQL API. Requires a project
with a PicardChunk blueprint that has token, chunk, and manifestId text fields.

Requires: aiohttp, project_id, API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "caisy-content"
_BASE          = "https://cloud.caisy.io/api/v3/e"
_API_DOCS_URL  = "https://caisy.io/developer/docs/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:faf14877272b8a18"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CaisyContentAdapter(Adapter):

    def __init__(
        self,
        *,
        project_id: str = "",
        api_key: str = "",
    ) -> None:
        self._project_id = project_id
        self._api_key = api_key
        self._reg: dict[str, str] = {}
        self._session = None

    def _endpoint(self) -> str:
        return f"{_BASE}/{self._project_id}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "x-caisy-apikey": self._api_key,
                "Content-Type": "application/json",
            })
        return self._session

    async def _gql(self, query: str, variables: dict) -> dict:
        session = await self._get_session()
        async with session.post(
            self._endpoint(),
            json={"query": query, "variables": variables},
        ) as resp:
            resp.raise_for_status()
            return await resp.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=131072,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,caisy-api-key", "substrate": "caisy-cms-document"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        result = await self._gql(
            """
            mutation PutPicardChunk($input: PutPicardChunkInput!) {
              putPicardChunk(input: $input) {
                documentId
              }
            }
            """,
            {"input": {"token": token, "chunk": encoded_chunk, "manifestId": manifest_id}},
        )
        doc_id = result.get("data", {}).get("putPicardChunk", {}).get("documentId", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "doc_id": doc_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        result = await self._gql(
            """
            query GetPicardChunk($id: ID!) {
              PicardChunk(id: $id) {
                chunk
              }
            }
            """,
            {"id": loc["doc_id"]},
        )
        chunk = result.get("data", {}).get("PicardChunk", {}).get("chunk", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            await self._gql(
                """
                mutation DeletePicardChunk($id: ID!) {
                  deletePicardChunk(id: $id) { documentId }
                }
                """,
                {"id": loc["doc_id"]},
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
                query ListPicardChunks($manifestId: String) {
                  allPicardChunk(where: {manifestId: {eq: $manifestId}}) {
                    edges {
                      node {
                        documentId
                        token
                      }
                    }
                  }
                }
                """,
                {"manifestId": manifest_id},
            )
            edges = result.get("data", {}).get("allPicardChunk", {}).get("edges", [])
            for edge in edges:
                node = edge.get("node", {})
                tok = node.get("token", "")
                if tok and tok not in seen:
                    seen.add(tok)
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({
                            "token": tok,
                            "doc_id": node.get("documentId", ""),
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
                    location=json.dumps({"token": token, "doc_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._project_id or not self._api_key:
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
