"""Echo protocol adapter (RFC 862) -- in-process server.

Each chunk gets its own port binding. Connecting echoes back that chunk.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "echo-protocol"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc862"
_API_VERSION   = "RFC-862"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class EchoProtocolAdapter(Adapter):
    """RFC 862 Echo server where each chunk gets its own dedicated port."""

    def __init__(self, host: str = "127.0.0.1") -> None:
        self._host = host
        self._store: dict[str, tuple[str, int, asyncio.AbstractServer]] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65_536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "echo-rfc862", "layer": "transport"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        chunk_bytes = encoded_chunk.encode()

        def make_factory(data: bytes) -> type:
            class _EchoProtocol(asyncio.Protocol):
                def connection_made(self, transport: asyncio.BaseTransport) -> None:
                    transport.write(data)  # type: ignore[arg-type]
                    transport.close()  # type: ignore[attr-defined]
            return _EchoProtocol

        server = await asyncio.get_event_loop().create_server(
            make_factory(chunk_bytes), self._host, 0
        )
        port = server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        self._store[token] = (encoded_chunk, port, server)
        return StoredChunkRef(
            adapter_name=_ADAPTER_NAME,
            location=json.dumps({"token": token, "port": port}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token not in self._store:
            raise KeyError(f"chunk {token!r} not found")
        return self._store[token][0]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        if token not in self._store:
            return False
        _, _, server = self._store.pop(token)
        server.close()
        await server.wait_closed()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, (encoded, port, _) in list(self._store.items()):
            try:
                if Chunk.decode(encoded).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_ADAPTER_NAME,
                        location=json.dumps({"token": token, "port": port}),
                    ))
            except Exception:
                pass
        return refs

    async def health_check(self) -> bool:
        try:
            server = await asyncio.get_event_loop().create_server(
                asyncio.Protocol, self._host, 0
            )
            server.close()
            await server.wait_closed()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        for _, _, server in list(self._store.values()):
            server.close()
            await server.wait_closed()
        self._store.clear()
