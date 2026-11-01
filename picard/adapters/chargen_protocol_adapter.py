"""Character Generator protocol adapter (RFC 864) -- in-process server.

Weaves encoded chunk into the chargen stream instead of repeating ASCII.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "chargen-protocol"
_LINE_LEN      = 72
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc864"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class ChargenProtocolAdapter(Adapter):
    """RFC 864 Chargen server with chunk woven into the output stream."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self._host = host
        self._port = port
        self._store: dict[str, str] = {}
        self._server: asyncio.AbstractServer | None = None
        self._actual_port: int = port

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=_LINE_LEN,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "chargen-rfc864", "layer": "application"},
        )

    async def _ensure_server(self) -> int:
        if self._server is not None:
            return self._actual_port

        def factory() -> asyncio.Protocol:
            adapter = self

            class _ChargenProtocol(asyncio.Protocol):
                def connection_made(self, transport: asyncio.BaseTransport) -> None:
                    chunk = next(iter(adapter._store.values()), "")
                    line = chunk[:_LINE_LEN].ljust(_LINE_LEN) + "\r\n"
                    transport.write(line.encode("ascii", errors="replace"))  # type: ignore[arg-type]
                    transport.close()  # type: ignore[attr-defined]

            return _ChargenProtocol()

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
