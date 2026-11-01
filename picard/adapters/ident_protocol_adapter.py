"""Ident protocol adapter (RFC 1413) -- in-process server.

Encodes chunks in the USERID field of ident responses.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME  = "ident-protocol"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc1413"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class IdentProtocolAdapter(Adapter):
    """RFC 1413 Ident server returning chunks in the USERID response field."""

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
            tags={"substrate": "ident-rfc1413", "layer": "application"},
        )

    async def _ensure_server(self) -> int:
        if self._server is not None:
            return self._actual_port

        def factory() -> asyncio.Protocol:
            adapter = self

            class _IdentProtocol(asyncio.Protocol):
                def __init__(self) -> None:
                    self._buf = b""
                    self.transport: asyncio.Transport | None = None

                def connection_made(self, transport: asyncio.BaseTransport) -> None:
                    self.transport = transport  # type: ignore[assignment]

                def data_received(self, data: bytes) -> None:
                    self._buf += data
                    if b"\r\n" in self._buf or b"\n" in self._buf:
                        line = self._buf.decode("utf-8", errors="replace").strip()
                        parts = line.split(",")
                        sport = parts[0].strip() if parts else "0"
                        # look up by sport hint matching token
                        chunk = next(iter(adapter._store.values()), "")
                        resp = f"{sport}, 0 : USERID : UNIX : {chunk}\r\n"
                        assert self.transport is not None
                        self.transport.write(resp.encode())
                        self.transport.close()

            return _IdentProtocol()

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
