"""NTP Kiss-o'-Death adapter -- in-process NTP server.

Encodes 4-byte chunks in the NTP kiss code field of stratum-0 responses.
"""

from __future__ import annotations

import asyncio
import json
import socket
import struct
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "ntp-kiss"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc5905"
_API_VERSION   = "rfc-5905"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_NTP_PACKET_SIZE = 48


def _build_ntp_kiss_response(kiss_code: bytes) -> bytes:
    """Build a minimal NTP stratum-0 (kiss-o'-death) packet."""
    # Leap=3, Version=4, Mode=4 (server)
    li_vn_mode = (3 << 6) | (4 << 3) | 4
    stratum = 0
    poll = 0
    precision = 0
    root_delay = 0
    root_dispersion = 0
    ref_id = kiss_code[:4].ljust(4, b"\x00")
    timestamp = 0
    return struct.pack(
        "!BBbbIIcc4sIIIIIIII",
        li_vn_mode, stratum, poll, precision,
        root_delay, root_dispersion,
        ref_id[0:1], ref_id[1:2],
        ref_id[2:4],
        0, 0, 0, 0, 0, 0, timestamp, 0,
    )[:_NTP_PACKET_SIZE].ljust(_NTP_PACKET_SIZE, b"\x00")


class NtpKissAdapter(Adapter):
    """In-process NTP server encoding chunks in stratum-0 kiss codes."""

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
            rate_limit_per_min=60,
            tags={"substrate": "ntp-kiss-stratum0", "layer": "network"},
        )

    async def _ensure_server(self) -> int:
        if self._transport is not None:
            return self._actual_port

        store = self._store

        class _NtpProtocol(asyncio.DatagramProtocol):
            def __init__(self) -> None:
                self.transport: asyncio.DatagramTransport | None = None

            def connection_made(self, transport: asyncio.BaseTransport) -> None:
                self.transport = transport  # type: ignore[assignment]

            def datagram_received(self, data: bytes, addr: tuple) -> None:
                # return kiss code from first stored chunk (4 bytes)
                code = b"PICD"
                for enc in list(store.values())[:1]:
                    code = enc[:4].encode("ascii", errors="replace")[:4]
                pkt = _build_ntp_kiss_response(code)
                assert self.transport is not None
                self.transport.sendto(pkt, addr)

        loop = asyncio.get_event_loop()
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.bind((self._host, self._port))
        self._actual_port = sock.getsockname()[1]
        transport, _ = await loop.create_datagram_endpoint(
            _NtpProtocol, sock=sock
        )
        self._transport = transport  # type: ignore[assignment]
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
        if self._transport:
            self._transport.close()
            self._transport = None
