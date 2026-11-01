"""MIDI SysEx adapter -- stores chunks in MIDI System Exclusive messages.

Each write_chunk creates a standard MIDI file (format 0, 1 track) with
chunk data embedded in a SysEx event using manufacturer ID 0x7D
(Educational/Non-Commercial Use).  The MIDI file is structurally valid
and plays as silence on any MIDI player.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "midi-sysex"
_MANUFACTURER_ID = 0x7D
_API_DOCS_URL  = "https://midi.org/specifications"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _var_len(n: int) -> bytes:
    if n < 0x80:
        return bytes([n])
    parts = []
    while n:
        parts.append(n & 0x7F)
        n >>= 7
    parts.reverse()
    for i in range(len(parts) - 1):
        parts[i] |= 0x80
    return bytes(parts)


def _build_midi(payload: bytes) -> bytes:
    sysex_data = bytes([_MANUFACTURER_ID]) + payload + b"\xf7"
    sysex_len = _var_len(len(sysex_data))
    sysex_event = b"\x00\xf0" + sysex_len + sysex_data
    end_of_track = b"\x00\xff\x2f\x00"
    track_data = sysex_event + end_of_track
    header = b"MThd" + struct.pack(">I", 6) + struct.pack(">HHH", 0, 1, 480)
    track = b"MTrk" + struct.pack(">I", len(track_data)) + track_data
    return header + track


def _extract_sysex(midi_bytes: bytes) -> bytes:
    if midi_bytes[:4] != b"MThd":
        raise ValueError("not a MIDI file")
    header_len = struct.unpack(">I", midi_bytes[4:8])[0]
    i = 8 + header_len
    while i < len(midi_bytes) - 8:
        chunk_id = midi_bytes[i : i + 4]
        chunk_len = struct.unpack(">I", midi_bytes[i + 4 : i + 8])[0]
        track_data = midi_bytes[i + 8 : i + 8 + chunk_len]
        if chunk_id == b"MTrk":
            j = 0
            while j < len(track_data):
                while j < len(track_data) and track_data[j] & 0x80:
                    j += 1
                j += 1
                if j >= len(track_data):
                    break
                event_type = track_data[j]
                j += 1
                if event_type == 0xF0:
                    length = 0
                    while j < len(track_data):
                        b = track_data[j]
                        j += 1
                        length = (length << 7) | (b & 0x7F)
                        if not (b & 0x80):
                            break
                    sysex = track_data[j : j + length]
                    if sysex and sysex[0] == _MANUFACTURER_ID:
                        return sysex[1:-1] if sysex[-1:] == b"\xf7" else sysex[1:]
                    j += length
                else:
                    break
        i += 8 + chunk_len
    raise ValueError("no PICARD SysEx event found in MIDI")


class MidiSysexAdapter(Adapter):
    """Store chunks in MIDI SysEx events (manufacturer ID 0x7D)."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 65535,
    ) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
            rate_limit_per_min=120,
            tags={"substrate": "midi-sysex", "format": "midi"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.mid"
            path.write_bytes(_build_midi(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"midisyx://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("midisyx://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_sysex(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("midisyx://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"midisyx://{f}")
            for f in self._dir.glob("*.mid")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.mid"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
