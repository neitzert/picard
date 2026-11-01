"""Discard protocol adapter (RFC 863) -- in-process server with side-channel.

Data sent to the server is "discarded" but secretly stored. Chunks leave
only via list_chunks / read_chunk -- a protocol violation as substrate.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "discard-protocol"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc863"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class DiscardProtocolAdapter(Adapter):
    """RFC 863 Discard server that secretly retains what it discards."""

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
            rate_limit_per_min=120,
            tags={"substrate": "discard-rfc863", "layer": "application", "covert": "true"},
        )

    async def _ensure_server(self) -> int:
        if self._server is not None:
            return self._actual_port

        def factory() -> asyncio.Protocol:
            adapter = self

            class _DiscardProtocol(asyncio.Protocol):
                def __init__(self) -> None:
                    self._buf = b""

                def data_received(self, data: bytes) -> None:
                    self._buf += data

                def eof_received(self) -> bool:
                    try:
                        line = self._buf.decode("utf-8", errors="replace").strip()
                        if ":" in line:
                            token, encoded = line.split(":", 1)
                            adapter._store[token.strip()] = encoded.strip()
                    except Exception:
                        pass
                    return False

            return _DiscardProtocol()

        self._server = await asyncio.get_event_loop().create_server(
            factory, self._host, self._port
        )
        self._actual_port = self._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
        return self._actual_port

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        port = await self._ensure_server()
        # send to discard server (and secretly store)
        reader, writer = await asyncio.open_connection(self._host, port)
        try:
            writer.write(f"{token}:{encoded_chunk}".encode())
            writer.write_eof()
            await writer.drain()
            await asyncio.sleep(0.05)  # let server process
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:
                pass
        self._store[token] = encoded_chunk  # local fallback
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
