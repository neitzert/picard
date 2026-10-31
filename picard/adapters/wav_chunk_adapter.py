"""WAV RIFF chunk adapter -- stores chunks in non-standard RIFF chunks.

WAV files use a RIFF container. Unknown 4-letter chunk IDs are ignored by
most audio software. Uses the 'pcrd' (PCM reserved data) tag.
Carrier files: ~/.picard/stego/wav-chunk/.
"""
from __future__ import annotations

import json
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "wav-chunk"
_STORE = Path.home() / ".picard" / "stego" / "wav-chunk"
_CHUNK_ID = b"pcrd"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


def _build_wav(payload: bytes) -> bytes:
    # Minimal WAV with a silent 1-sample fmt chunk + picard data chunk
    fmt_data = struct.pack("<HHIIHH", 1, 1, 44100, 88200, 2, 16)  # PCM, mono, 44100 Hz, 16-bit
    data_payload = b"\x00\x00"  # 1 sample silence
    # RIFF structure
    def chunk(tag: bytes, data: bytes) -> bytes:
        size = len(data)
        if size % 2:
            data += b"\x00"
        return tag + struct.pack("<I", size) + data
    body = b"WAVE" + chunk(b"fmt ", fmt_data) + chunk(b"data", data_payload) + chunk(_CHUNK_ID, payload)
    return chunk(b"RIFF", body)


def _extract_picard_chunk(wav_bytes: bytes) -> bytes:
    pos = 12  # skip RIFF header + WAVE
    while pos + 8 <= len(wav_bytes):
        tag = wav_bytes[pos:pos+4]
        raw_size = struct.unpack_from("<I", wav_bytes, pos+4)[0]
        padded_size = raw_size + (raw_size % 2)
        if tag == _CHUNK_ID:
            return wav_bytes[pos+8:pos+8+raw_size]
        pos += 8 + padded_size
    raise KeyError("picard chunk not found in wav")


class WavChunkAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "wav-riff-nonstandard-chunk"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.wav"
        payload = encoded_chunk.encode("utf-8")
        path.write_bytes(_build_wav(payload))
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        wav_bytes = Path(loc["path"]).read_bytes()
        return _extract_picard_chunk(wav_bytes).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        p = Path(loc["path"])
        if p.exists():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not _STORE.exists():
            return []
        refs = []
        for f in _STORE.glob(f"{manifest_id}_*.wav"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
