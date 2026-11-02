"""XML-RPC struct adapter -- stores chunks in a self-hosted XML-RPC server.

Starts a minimal xmlrpc.server.SimpleXMLRPCServer in a background thread.
Chunks are stored in an in-process dict and served via XML-RPC methods.
Uses only Python stdlib -- no external dependencies.

The server is bound to a random free port on localhost.
"""

from __future__ import annotations

import asyncio
import socket
import threading
import xmlrpc.client  # nosemgrep: python.lang.security.use-defused-xmlrpc.use-defused-xmlrpc (in-process loopback XML-RPC server, no untrusted peers)
import xmlrpc.server  # nosemgrep: python.lang.security.use-defused-xmlrpc.use-defused-xmlrpc (in-process loopback XML-RPC server, no untrusted peers)
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "xmlrpc-struct"
_API_DOCS_URL  = "https://xmlrpc.com/spec.md"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8636770e0f5b3492"
_AUTH_TYPE     = "none"


class _ChunkStore:
    def __init__(self):
        self._data: dict[str, str] = {}

    def store(self, chunk_id: str, data: str) -> bool:
        self._data[chunk_id] = data
        return True

    def retrieve(self, chunk_id: str) -> str:
        if chunk_id not in self._data:
            raise KeyError(f"chunk not found: {chunk_id}")
        return self._data[chunk_id]

    def remove(self, chunk_id: str) -> bool:
        return self._data.pop(chunk_id, None) is not None

    def list_all(self) -> list:
        return list(self._data.keys())

    def ping(self) -> bool:
        return True


def _find_free_port() -> int:
    with socket.socket() as s:
        s.bind(("localhost", 0))
        return s.getsockname()[1]


class XMLRPCStructAdapter(Adapter):
    """Scatter chunks via a self-hosted XML-RPC server (stdlib only)."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 0,
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._host = host
        self._port = port if port else _find_free_port()
        self._max = max_chunk_bytes
        self._store = _ChunkStore()
        self._server: xmlrpc.server.SimpleXMLRPCServer | None = None
        self._thread: threading.Thread | None = None
        self._started = False

    def _start_server(self) -> None:
        if self._started:
            return
        self._server = xmlrpc.server.SimpleXMLRPCServer(
            (self._host, self._port),
            logRequests=False,
            allow_none=True,
        )
        self._server.register_instance(self._store)
        self._server.register_introspection_functions()
        self._thread = threading.Thread(
            target=self._server.serve_forever,
            daemon=True,
            name="picard-xmlrpc",
        )
        self._thread.start()
        self._started = True

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=False,
            tags={
                "substrate": "xmlrpc-in-process",
                "port": str(self._port),
            },
        )

    def _client(self) -> xmlrpc.client.ServerProxy:
        return xmlrpc.client.ServerProxy(
            f"http://{self._host}:{self._port}", allow_none=True
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        self._start_server()
        import hashlib
        chunk_id = hashlib.sha256(payload).hexdigest()[:24]

        def _call():
            self._client().store(chunk_id, encoded_chunk)
            return chunk_id

        cid = await asyncio.to_thread(_call)
        location = f"xmlrpc-struct://localhost:{self._port}/{cid}"
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        self._start_server()
        chunk_id = ref.location.rsplit("/", 1)[-1]

        def _call():
            return self._client().retrieve(chunk_id)

        return await asyncio.to_thread(_call)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._start_server()
        chunk_id = ref.location.rsplit("/", 1)[-1]

        def _call():
            return self._client().remove(chunk_id)

        return await asyncio.to_thread(_call)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        self._start_server()
        from picard.chunker import Chunk

        def _call():
            return self._client().list_all()

        all_ids = await asyncio.to_thread(_call)
        refs = []
        for cid in all_ids:
            try:
                data = self._store._data.get(cid, "")
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(
                        StoredChunkRef(
                            adapter_name=_NAME,
                            location=f"xmlrpc-struct://localhost:{self._port}/{cid}",
                        )
                    )
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        self._start_server()
        try:
            def _call():
                return self._client().ping()
            return await asyncio.to_thread(_call)
        except Exception:
            return False

    async def close(self) -> None:
        if self._server:
            self._server.shutdown()
            self._server = None
            self._started = False
