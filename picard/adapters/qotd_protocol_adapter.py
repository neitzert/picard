"""Quote of the Day protocol adapter (RFC 865) -- in-process server.

Serves encoded chunks as QOTD responses.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "qotd-protocol"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc865"
_API_VERSION   = "rfc865"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class QotdProtocolAdapter(Adapter):
    """RFC 865 QOTD server embedding chunks in quote responses."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self._host = host
        self._port = port
        self._store: dict[str, str] = {}
        self._server: asyncio.AbstractServer | None = None
        self._actual_port: int = port
        self._last_token: str | None = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=512,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "qotd-rfc865", "layer": "application"},
        )

    async def _ensure_server(self) -> int:
        if self._server is not None:
            return self._actual_port

        def factory() -> asyncio.Protocol:
            adapter = self

            class _QotdProtocol(asyncio.Protocol):
                def connection_made(self, transport: asyncio.BaseTransport) -> None:
                    chunk = ""
                    if adapter._last_token and adapter._last_token in adapter._store:
                        chunk = adapter._store[adapter._last_token]
                    transport.write((chunk + "\r\n").encode())  # type: ignore[arg-type]
                    transport.close()  # type: ignore[attr-defined]

            return _QotdProtocol()

        self._server = await asyncio.get_event_loop().create_server(
            factory, self._host, self._port
        )
        self._actual_port = self._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        return self._actual_port

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        self._store[token] = encoded_chunk
        self._last_token = token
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
        existed = token in self._store
        self._store.pop(token, None)
        if self._last_token == token:
            self._last_token = next(iter(self._store), None)
        return existed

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
