"""QuestDB adapter -- stores chunks via the QuestDB InfluxDB Line Protocol.

Each chunk is a row in the ``picard_chunks`` table, written via ILP TCP
(port 9009 by default).  Reads are done via the REST query API (port 9000).

Requires: pip install questdb httpx
Environment: QUESTDB_HOST (default localhost)
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "questdb"
_API_DOCS_URL  = "https://questdb.io/docs/reference/api/rest/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class QuestDBAdapter(Adapter):
    """Scatter chunks into QuestDB via ILP + REST."""

    def __init__(
        self,
        host: str | None = None,
        *,
        ilp_port: int = 9009,
        rest_port: int = 9000,
        max_chunk_bytes: int = 65_000,
    ) -> None:
        self._host = host or os.environ.get("QUESTDB_HOST", "localhost")
        self._ilp_port = ilp_port
        self._rest_port = rest_port
        self._max = max_chunk_bytes
        self._sender = None
        self._http = None

    async def _get_sender(self):
        if self._sender is not None:
            return self._sender
        from questdb.ingress import Sender

        self._sender = Sender.from_conf(
            f"tcp::addr={self._host}:{self._ilp_port};"
        )
        self._sender.__enter__()
        return self._sender

    async def _get_http(self):
        if self._http is not None:
            return self._http
        import httpx

        self._http = httpx.AsyncClient(base_url=f"http://{self._host}:{self._rest_port}")
        return self._http

    @staticmethod
    def _row_id(manifest_id: str, block_index: int, chunk_index: int) -> str:
        return f"{manifest_id}:{block_index}:{chunk_index}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        from questdb.ingress import TimestampNanos

        sender = await self._get_sender()
        chunk = Chunk.decode(encoded_chunk)
        row_id = self._row_id(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        sender.row(
            "picard_chunks",
            symbols={"manifest_id": chunk.manifest_id},
            columns={
                "row_id": row_id,
                "block_index": chunk.block_index,
                "chunk_index": chunk.chunk_index,
                "data": encoded_chunk,
            },
            at=TimestampNanos.now(),
        )
        sender.flush()
        loc = json.dumps({"manifest_id": chunk.manifest_id, "row_id": row_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        http = await self._get_http()
        loc = json.loads(ref.location)
        safe_id = loc["row_id"].replace("'", "''")
        q = f"SELECT data FROM picard_chunks WHERE row_id='{safe_id}' LIMIT 1"
        resp = await http.get("/exec", params={"query": q})
        resp.raise_for_status()
        body = resp.json()
        rows = body.get("dataset", [])
        if not rows:
            raise ValueError(f"chunk not found: {ref.location}")
        return rows[0][0]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        http = await self._get_http()
        loc = json.loads(ref.location)
        safe_id = loc["row_id"].replace("'", "''")
        q = f"DELETE FROM picard_chunks WHERE row_id='{safe_id}'"
        resp = await http.get("/exec", params={"query": q})
        resp.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        http = await self._get_http()
        safe = manifest_id.replace("'", "''")
        q = f"SELECT row_id FROM picard_chunks WHERE manifest_id='{safe}'"
        resp = await http.get("/exec", params={"query": q})
        resp.raise_for_status()
        body = resp.json()
        rows = body.get("dataset", [])
        return [
            StoredChunkRef(
                adapter_name=_ADAPTER_NAME,
                location=json.dumps({"manifest_id": manifest_id, "row_id": r[0]}),
            )
            for r in rows
        ]

    async def close(self) -> None:
        if self._sender is not None:
            try:
                self._sender.__exit__(None, None, None)
            except Exception:
                pass
            self._sender = None
        if self._http is not None:
            await self._http.aclose()
            self._http = None

    async def health_check(self) -> bool:
        try:
            http = await self._get_http()
            resp = await http.get("/")
            return resp.status_code < 500
        except Exception:
            return False
