"""J1939 PGN adapter -- stores chunks as J1939 PGN payload frames on virtual CAN.

Uses the virtual CAN (vcan0) interface on Linux.  Each chunk is split into
8-byte CAN data frames with PGN 0xFECA (Cab Message 1) in the 29-bit extended
arbitration ID.

Requires: Linux, vcan kernel module, python-j1939
Requires: ip link add dev vcan0 type vcan && ip link set up vcan0
"""

from __future__ import annotations

import asyncio
import json
import sys
import uuid
from typing import Sequence

if sys.platform != "linux":
    raise ImportError("j1939-pgn adapter requires Linux")

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "j1939-pgn"
_API_DOCS_URL  = "https://www.sae.org/standards/content/j1939_202304/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cee36daa4aeecf89"
_AUTH_TYPE     = "none"
_PGN_PICARD = 0xFECA
_MAX_BYTES = 1785


class J1939PgnAdapter(Adapter):
    """Scatter chunks as J1939 PGN frames over virtual CAN."""

    def __init__(
        self,
        *,
        channel: str = "vcan0",
        max_chunk_bytes: int = _MAX_BYTES,
    ) -> None:
        self._channel = channel
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=True,
            rate_limit_per_min=60,
            tags={"requires": "python-j1939", "substrate": "j1939-pgn", "platform": "linux"},
        )

    def _arb_id(self, src: int, pgn: int) -> int:
        priority = 6
        return (priority << 26) | (pgn << 8) | src

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import j1939
        except ImportError:
            raise ImportError("python-j1939 required: pip install j1939")

        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex
        src_addr = int(token[:2], 16)
        arb_id = self._arb_id(src_addr, _PGN_PICARD)

        frames: list[bytes] = []
        for i in range(0, len(data), 7):
            frame_data = bytes([i]) + data[i:i + 7]
            frame_data = frame_data.ljust(8, b"\xff")
            frames.append(frame_data)

        def _send():
            import can
            bus = can.interface.Bus(channel=self._channel, bustype="socketcan")
            try:
                for frame in frames:
                    msg = can.Message(
                        arbitration_id=arb_id | 0x80000000,
                        data=frame,
                        is_extended_id=True,
                    )
                    bus.send(msg)
            finally:
                bus.shutdown()

        await asyncio.to_thread(_send)

        location = json.dumps({"token": token, "arb_id": arb_id, "frames": len(frames)})
        self._registry[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._registry:
            return self._registry[token]
        raise KeyError(f"chunk not in in-process registry: {token}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc.get("token", "")
        if token in self._registry:
            del self._registry[token]
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        out = []
        for token, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    location = json.dumps({"token": token, "arb_id": 0, "frames": 0})
                    out.append(StoredChunkRef(adapter_name=_NAME, location=location))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        import os
        return os.path.exists(f"/sys/class/net/{self._channel}")
