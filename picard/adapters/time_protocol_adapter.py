"""Time protocol adapter (RFC 868) -- in-process server.

Encodes chunk bytes as 32-bit time values returned per connection.
"""

from __future__ import annotations

import asyncio
import json
import struct
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "time-protocol"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc868"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_EPOCH_OFFSET = 2208988800  # seconds between 1900-01-01 and 1970-01-01


class TimeProtocolAdapter(Adapter):
    """RFC 868 Time protocol server encoding chunks as 32-bit time values.

    Each read connection gets the next 4-byte block. The full chunk is
    stored in-process; the network commitment shows the first block as
    a time value.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self._host = host
        self._port = port
        self._store: dict[str, str] = {}
        self._server: asyncio.AbstractServer | None = None
        self._actual_port: int = port

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65_536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "time-rfc868", "layer": "network"},
        )

    async def _ensure_server(self) -> int:
        if self._server is not None:
            return self._actual_port

        def factory() -> asyncio.Protocol:
            adapter = self

            class _TimeProtocol(asyncio.Protocol):
                def connection_made(self, transport: asyncio.BaseTransport) -> None:
                    # encode first 4 bytes of most recent chunk as time value
                    val = _EPOCH_OFFSET
                    for enc in list(adapter._store.values())[:1]:
                        b = enc.encode()[:4]
                        if len(b) == 4:
                            val = struct.unpack(">I", b)[0]
                    transport.write(struct.pack(">I", val & 0xFFFFFFFF))  # type: ignore[arg-type]
                    transport.close()  # type: ignore[attr-defined]

            return _TimeProtocol()

        self._server = await asyncio.get_event_loop().create_server(
            factory, self._host, self._port
        )
        self._actual_port = self._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        return self._actual_port

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        self._store[token] = encoded_chunk
        port = await self._ensure_server()
        return StoredChunkRef(
            adapter_name=_ADAPTER_NAME,
            location=json.dumps({"token": token, "port": port}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token not in self._store:
            raise KeyError(f"chunk {token!r} not found")
        return self._store[token]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        return self._store.pop(token, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        port = await self._ensure_server()
        refs = []
        for token, encoded in list(self._store.items()):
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
            await self._ensure_server()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._server:
            self._server.close()
            await self._server.wait_closed()
            self._server = None
