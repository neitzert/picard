"""WAV BEXT chunk adapter -- stores chunks in WAV Broadcast Extension metadata.

The EBU Broadcast Wave Format (BWF) 'bext' chunk is used in broadcast
audio to carry provenance metadata.  Each write_chunk creates a minimal
WAV with chunk data embedded in the 602-byte bext CodingHistory field,
which is a free-text field with no enforced content restrictions.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "wav-bext"
_API_DOCS_URL  = "https://tech.ebu.ch/docs/tech/tech3285.pdf"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ee09832d7d04b86d"
_AUTH_TYPE     = "none"
_CODING_HISTORY_MAX = 65534


def _riff_chunk(id4: bytes, data: bytes) -> bytes:
    padded = data + (b"\x00" if len(data) % 2 else b"")
    return id4 + struct.pack("<I", len(data)) + padded


def _build_bext(payload: bytes) -> bytes:
    if len(payload) > _CODING_HISTORY_MAX:
        raise ValueError(f"payload exceeds bext CodingHistory limit ({_CODING_HISTORY_MAX})")
    description = b"PICARD broadcast wave\x00" + b"\x00" * (256 - 22)
    originator = b"picard-store\x00" + b"\x00" * (32 - 13)
    orig_ref = b"\x00" * 32
    orig_date = b"2000:01:01"
    orig_time = b"00:00:00"
    time_ref = struct.pack("<Q", 0)
    version = struct.pack("<H", 1)
    umid = b"\x00" * 64
    loudness = b"\x00" * 10
    reserved = b"\x00" * 180
    coding_history = payload + b"\x00"
    bext_data = (
        description
        + originator
        + orig_ref
        + orig_date
        + orig_time
        + time_ref
        + version
        + umid
        + loudness
        + reserved
        + coding_history
    )
    return bext_data


def _build_wav(payload: bytes) -> bytes:
    fmt = struct.pack("<HHIIHH", 1, 1, 44100, 88200, 2, 16)
    silence = struct.pack("<h", 0)
    bext_data = _build_bext(payload)
    chunks = (
        _riff_chunk(b"fmt ", fmt)
        + _riff_chunk(b"data", silence)
        + _riff_chunk(b"bext", bext_data)
    )
    riff_body = b"WAVE" + chunks
    return b"RIFF" + struct.pack("<I", len(riff_body)) + riff_body


def _extract_payload(wav_bytes: bytes) -> bytes:
    if wav_bytes[:4] != b"RIFF" or wav_bytes[8:12] != b"WAVE":
        raise ValueError("not a WAV file")
    i = 12
    while i < len(wav_bytes) - 8:
        chunk_id = wav_bytes[i : i + 4]
        chunk_len = struct.unpack("<I", wav_bytes[i + 4 : i + 8])[0]
        chunk_data = wav_bytes[i + 8 : i + 8 + chunk_len]
        if chunk_id == b"bext":
            coding_history = chunk_data[602:]
            return coding_history.rstrip(b"\x00")
        i += 8 + chunk_len + (chunk_len % 2)
    raise ValueError("no bext chunk found in WAV")


class WavBextAdapter(Adapter):
    """Store chunks in WAV BWF BEXT CodingHistory field."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 65534,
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
            tags={"substrate": "wav-bext-coding-history", "format": "wav"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.wav"
            path.write_bytes(_build_wav(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"wavbext://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("wavbext://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("wavbext://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"wavbext://{f}")
            for f in self._dir.glob("*.wav")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.wav"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
