"""Fauna adapter -- stores chunks as Fauna documents in a collection.

Each chunk is a document in the ``picard_chunks`` collection.
Uses the Fauna HTTP query API (FQL v10).

Requires: pip install httpx
Environment: FAUNA_SECRET
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "fauna"
_FAUNA_URL     = "https://db.fauna.com/query/1"
_API_DOCS_URL  = "https://docs.fauna.com/fauna/current/reference/http/"
_API_VERSION   = "v10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class FaunaAdapter(Adapter):
    """Scatter chunks into Fauna serverless document DB."""

    def __init__(
        self,
        secret: str | None = None,
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._secret = secret or os.environ.get("FAUNA_SECRET", "")
        self._max = max_chunk_bytes
        self._session = None
        self._initialized = False

    async def _get_session(self):
        if self._session is not None:
            return self._session
        import httpx

        self._session = httpx.AsyncClient(
            headers={
                "Authorization": f"Bearer {self._secret}",
                "Content-Type": "application/json",
            }
        )
        return self._session

    async def _fql(self, query: str) -> dict:
        session = await self._get_session()
        resp = await session.post(_FAUNA_URL, json={"query": query})
        resp.raise_for_status()
        return resp.json()

    async def _ensure_collection(self):
        if self._initialized:
            return
        await self._fql(
            "if (Collection.byName('picard_chunks') == null) { Collection.create({name: 'picard_chunks'}) }"
        )
        self._initialized = True

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        await self._ensure_collection()
        chunk = Chunk.decode(encoded_chunk)
        chunk_id = f"{chunk.manifest_id}:{chunk.block_index}:{chunk.chunk_index}"
        q = (
            f"let existing = picard_chunks.where(.chunk_id == '{chunk_id}').first()\n"
            f"if (existing != null) {{\n"
            f"  existing.replace({{chunk_id: '{chunk_id}', manifest_id: '{chunk.manifest_id}', "
            f"block_index: {chunk.block_index}, chunk_index: {chunk.chunk_index}, "
            f"data: '{encoded_chunk.replace(chr(39), chr(92)+chr(39))}'}})\n"
            f"}} else {{\n"
            f"  picard_chunks.create({{chunk_id: '{chunk_id}', manifest_id: '{chunk.manifest_id}', "
            f"block_index: {chunk.block_index}, chunk_index: {chunk.chunk_index}, "
            f"data: '{encoded_chunk.replace(chr(39), chr(92)+chr(39))}'}})\n"
            f"}}"
        )
        result = await self._fql(q)
        doc_id = result.get("data", {}).get("id", chunk_id)
        loc = json.dumps({"manifest_id": chunk.manifest_id, "doc_id": doc_id, "chunk_id": chunk_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        await self._ensure_collection()
        loc = json.loads(ref.location)
        chunk_id = loc["chunk_id"].replace("'", "\\'")
        result = await self._fql(
            f"picard_chunks.where(.chunk_id == '{chunk_id}').first()"
        )
        doc = result.get("data")
        if doc is None:
            raise ValueError(f"chunk not found: {ref.location}")
        return doc["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        await self._ensure_collection()
        loc = json.loads(ref.location)
        chunk_id = loc["chunk_id"].replace("'", "\\'")
        await self._fql(
            f"let doc = picard_chunks.where(.chunk_id == '{chunk_id}').first()\n"
            f"if (doc != null) {{ doc.delete() }}"
        )
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        await self._ensure_collection()
        safe = manifest_id.replace("'", "\\'")
        result = await self._fql(
            f"picard_chunks.where(.manifest_id == '{safe}') {{ id, chunk_id, manifest_id }}"
        )
        docs = result.get("data", {}).get("data", [])
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps(
                    {
                        "manifest_id": manifest_id,
                        "doc_id": d["id"],
                        "chunk_id": d["chunk_id"],
                    }
                ),
            )
            for d in docs
        ]

    async def close(self) -> None:
        if self._session is not None:
            await self._session.aclose()
            self._session = None

    async def health_check(self) -> bool:
        try:
            result = await self._fql("1 + 1")
            return result.get("data") == 2
        except Exception:
            return False
