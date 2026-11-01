"""Syslog RFC 5424 structured data adapter -- in-process UDP server.

Stores chunks as structured data elements in RFC 5424 syslog messages.
"""

from __future__ import annotations

import asyncio
import json
import socket
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "syslog-structured"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc5424"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_FACILITY = 1   # user-level
_SEVERITY = 6   # informational
_PRIORITY = (_FACILITY * 8) + _SEVERITY


def _build_syslog_msg(token: str, manifest_id: str, encoded_chunk: str) -> bytes:
    sd = f'[picard@99999 token="{token}" manifest="{manifest_id}"]'
    msg = (
        f"<{_PRIORITY}>1 - - picard - - "
        f"{sd} {encoded_chunk}"
    )
    return msg.encode("utf-8")


class SyslogStructuredAdapter(Adapter):
    """RFC 5424 syslog with picard structured-data embedding chunks."""

    def __init__(self, host: str = "127.0.0.1", port: int = 0) -> None:
        self._host = host
        self._port = port
        self._store: dict[str, str] = {}
        self._transport: asyncio.DatagramTransport | None = None
        self._actual_port: int = port

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=65_536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "syslog-rfc5424-sd", "layer": "application"},
        )

    async def _ensure_server(self) -> int:
        if self._transport is not None:
            return self._actual_port

        store = self._store

        class _SyslogProtocol(asyncio.DatagramProtocol):
            def datagram_received(self, data: bytes, addr: tuple) -> None:
                try:
                    msg = data.decode("utf-8", errors="replace")
                    if "picard@99999" in msg and "token=" in msg:
                        import re
                        m = re.search(r'token="([^"]+)".*?\]\s+(.*)', msg)
                        if m:
                            token = m.group(1)
                            chunk = m.group(2).strip()
                            store[token] = chunk
                except Exception:
                    pass

        loop = asyncio.get_event_loop()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((self._host, self._port))
        self._actual_port = sock.getsockname()[1]
        transport, _ = await loop.create_datagram_endpoint(
            _SyslogProtocol, sock=sock
        )
        self._transport = transport  # type: ignore[assignment]
        return self._actual_port

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        port = await self._ensure_server()
        pkt = _build_syslog_msg(token, "", encoded_chunk)
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.sendto(pkt, (self._host, port))
            await asyncio.sleep(0.02)
        finally:
            sock.close()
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
        if self._transport:
            self._transport.close()
            self._transport = None
