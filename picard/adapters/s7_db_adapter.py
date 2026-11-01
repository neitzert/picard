"""Siemens S7 data block adapter -- stores chunks in S7 PLC data blocks.

Uses the snap7 library to write and read DB1 byte arrays on a Siemens S7 PLC
(or compatible simulator like S7-PLCSIM, TIA Portal, or snap7 test server).

Requires: pip install picard-store[s7]  (python-snap7)
"""

from __future__ import annotations

import asyncio
import json
import struct
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "s7-db"
_DB_NUMBER = 1
_MAX_BYTES = 200
_API_DOCS_URL  = "https://python-snap7.readthedocs.io/en/latest/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:de5fa92072380ddc"
_AUTH_TYPE     = "none"


class S7DbAdapter(Adapter):
    """Scatter chunks into Siemens S7 PLC data block byte arrays."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 102,
        rack: int = 0,
        slot: int = 0,
        db_number: int = _DB_NUMBER,
        max_chunk_bytes: int = _MAX_BYTES,
    ) -> None:
        self._host = host
        self._port = port
        self._rack = rack
        self._slot = slot
        self._db = db_number
        self._max = max_chunk_bytes
        self._registry: dict[str, tuple[int, str]] = {}
        self._next_offset = 0

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
            rate_limit_per_min=30,
            tags={"requires": "python-snap7", "substrate": "s7-db", "protocol": "S7comm"},
        )

    def _connect(self):
        import snap7
        client = snap7.client.Client()
        client.connect(self._host, self._rack, self._slot, self._port)
        return client

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex
        offset = self._next_offset

        length_prefix = struct.pack(">H", len(data))
        payload = length_prefix + data
        padded = payload + b"\x00" * (len(payload) % 2)

        def _write():
            import snap7
            client = self._connect()
            try:
                buf = bytearray(padded)
                client.db_write(self._db, offset, buf)
            finally:
                client.disconnect()

        await asyncio.to_thread(_write)

        self._next_offset += len(padded)
        location = json.dumps({"offset": offset, "length": len(data), "token": token})
        self._registry[token] = (offset, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        offset = loc["offset"]
        length = loc["length"]

        def _read():
            client = self._connect()
            try:
                buf = client.db_read(self._db, offset, 2 + length)
                stored_len = struct.unpack(">H", bytes(buf[:2]))[0]
                return bytes(buf[2:2 + stored_len]).decode("utf-8")
            finally:
                client.disconnect()

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._registry:
            offset = self._registry[token][0]

            def _clear():
                client = self._connect()
                try:
                    client.db_write(self._db, offset, bytearray(2))
                finally:
                    client.disconnect()

            await asyncio.to_thread(_clear)
            del self._registry[token]
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        out = []
        for token, (offset, data) in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    location = json.dumps({"offset": offset, "length": len(data.encode()), "token": token})
                    out.append(StoredChunkRef(adapter_name=_NAME, location=location))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        try:
            import snap7  # noqa: F401
        except ImportError:
            return False
        try:
            def _ping():
                client = self._connect()
                client.disconnect()
            await asyncio.to_thread(_ping)
            return True
        except Exception:
            return False
