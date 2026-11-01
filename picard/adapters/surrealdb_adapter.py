"""SurrealDB adapter -- stores chunks in SurrealDB via its HTTP API.

Each chunk is a record in the ``picard_chunks`` table.
Record ID: ``picard_chunks:{manifest_id}_{block_index}_{chunk_index}``

Requires: pip install httpx
Environment: SURREALDB_URL (default http://localhost:8000),
             SURREALDB_USER, SURREALDB_PASS, SURREALDB_NS, SURREALDB_DB
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "surrealdb"
_API_DOCS_URL  = "https://surrealdb.com/docs/surrealdb/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class SurrealDBAdapter(Adapter):
    """Scatter chunks into SurrealDB via REST."""

    def __init__(
        self,
        url: str | None = None,
        *,
        user: str | None = None,
        password: str | None = None,
        namespace: str = "picard",
        database: str = "picard",
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._url = (url or os.environ.get("SURREALDB_URL", "http://localhost:8000")).rstrip("/")
        self._user = user or os.environ.get("SURREALDB_USER", "root")
        self._password = password or os.environ.get("SURREALDB_PASS", "root")
        self._ns = namespace or os.environ.get("SURREALDB_NS", "picard")
        self._db = database or os.environ.get("SURREALDB_DB", "picard")
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        if self._session is not None:
            return self._session
        import httpx

        self._session = httpx.AsyncClient(
            base_url=self._url,
            auth=(self._user, self._password),
            headers={
                "NS": self._ns,
                "DB": self._db,
                "Accept": "application/json",
            },
        )
        return self._session

    @staticmethod
    def _record_id(manifest_id: str, block_index: int, chunk_index: int) -> str:
        safe = manifest_id.replace(":", "_").replace("-", "_")
        return f"picard_chunks:{safe}_{block_index}_{chunk_index}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        chunk = Chunk.decode(encoded_chunk)
        record_id = self._record_id(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        payload = {
            "manifest_id": chunk.manifest_id,
            "block_index": chunk.block_index,
            "chunk_index": chunk.chunk_index,
            "data": encoded_chunk,
        }
        resp = await session.put(f"/key/{record_id}", json=payload)
        resp.raise_for_status()
        loc = json.dumps(
            {
                "manifest_id": chunk.manifest_id,
                "record_id": record_id,
            }
        )
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        loc = json.loads(ref.location)
        resp = await session.get(f"/key/{loc['record_id']}")
        resp.raise_for_status()
        body = resp.json()
        records = body[0].get("result", []) if isinstance(body, list) else []
        if not records:
            raise ValueError(f"chunk not found: {ref.location}")
        return records[0]["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        session = await self._get_session()
        loc = json.loads(ref.location)
        resp = await session.delete(f"/key/{loc['record_id']}")
        resp.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        safe = manifest_id.replace(":", "_").replace("-", "_")
        query = f"SELECT * FROM picard_chunks WHERE manifest_id = '{manifest_id}' LIMIT 10000;"
        resp = await session.post("/sql", content=query, headers={"Content-Type": "text/plain"})
        resp.raise_for_status()
        body = resp.json()
        records = body[0].get("result", []) if isinstance(body, list) else []
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps(
                    {
                        "manifest_id": manifest_id,
                        "record_id": self._record_id(
                            manifest_id, r["block_index"], r["chunk_index"]
                        ),
                    }
                ),
            )
            for r in records
        ]

    async def close(self) -> None:
        if self._session is not None:
            await self._session.aclose()
            self._session = None

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            resp = await session.get("/health")
            return resp.status_code == 200
        except Exception:
            return False
