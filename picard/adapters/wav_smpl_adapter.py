"""WAV smpl chunk adapter -- stores chunks in WAV sample-loop metadata.

The WAV 'smpl' chunk is used by samplers to store loop point and pitch
information.  Each write_chunk creates a minimal WAV (silence, 1 sample)
with chunk data appended in a custom 'PICD' sub-chunk within an 'smpl'
chunk.  Structurally valid RIFF/WAV.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "wav-smpl"
_API_DOCS_URL  = "https://tech.ebu.ch/docs/tech/tech3285.pdf"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ee09832d7d04b86d"
_AUTH_TYPE     = "none"


def _riff_chunk(id4: bytes, data: bytes) -> bytes:
    padded = data + (b"\x00" if len(data) % 2 else b"")
    return id4 + struct.pack("<I", len(data)) + padded


def _build_wav(payload: bytes) -> bytes:
    fmt = struct.pack("<HHIIHH", 1, 1, 44100, 88200, 2, 16)
    silence = struct.pack("<h", 0)
    smpl_fixed = struct.pack("<IIIIIIiII", 0, 60, 0, 44100, 0, 0, 0, 0, 1)
    loop_rec = struct.pack("<IIIIII", 0, 0, 0, 1, 0, 0)
    picd_inner = _riff_chunk(b"PICD", payload)
    smpl_data = smpl_fixed + loop_rec + picd_inner
    chunks = (
        _riff_chunk(b"fmt ", fmt)
        + _riff_chunk(b"data", silence)
        + _riff_chunk(b"smpl", smpl_data)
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
        if chunk_id == b"smpl":
            j = 60  # 36-byte fixed header + 24-byte loop record
            while j < len(chunk_data) - 8:
                sub_id = chunk_data[j : j + 4]
                sub_len = struct.unpack("<I", chunk_data[j + 4 : j + 8])[0]
                if sub_id == b"PICD":
                    return chunk_data[j + 8 : j + 8 + sub_len]
                j += 8 + sub_len + (sub_len % 2)
        i += 8 + chunk_len + (chunk_len % 2)
    raise ValueError("no PICD sub-chunk found in WAV smpl")


class WavSmplAdapter(Adapter):
    """Store chunks in WAV smpl chunk PICD sub-blocks."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 1_048_576,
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
            tags={"substrate": "wav-smpl-chunk", "format": "wav"},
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
        return StoredChunkRef(adapter_name=_NAME, location=f"wavsmpl://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("wavsmpl://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("wavsmpl://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"wavsmpl://{f}")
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
