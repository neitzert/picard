"""SRT subtitle adapter -- stores chunks in SRT subtitle files.

Each chunk becomes a subtitle cue with the chunk as text content.
Timecodes use a fixed zero-duration timestamp range.
Carrier files: ~/.picard/stego/srt-subtitle/.
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "srt-subtitle"
_STORE = Path.home() / ".picard" / "stego" / "srt-subtitle"
_TIMECODE = "00:00:00,000 --> 00:00:00,001"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SrtSubtitleAdapter(Adapter):

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=True,
            tags={"substrate": "srt-subtitle-text"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        chunk_id = uuid.uuid4().hex
        _STORE.mkdir(parents=True, exist_ok=True)
        path = _STORE / f"{manifest_id}_{chunk_id}.srt"
        srt = f"1\n{_TIMECODE}\n{encoded_chunk}\n\n"
        path.write_text(srt, encoding="utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path), "chunk_id": chunk_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        text = Path(loc["path"]).read_text(encoding="utf-8")
        lines = text.strip().splitlines()
        # SRT format: index, timecode, text...
        for i, line in enumerate(lines):
            if "-->" in line and i + 1 < len(lines):
                return lines[i + 1]
        raise KeyError("chunk not found in srt")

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
        for f in _STORE.glob(f"{manifest_id}_*.srt"):
            chunk_id = f.stem.split("_", 1)[-1]
            refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f), "chunk_id": chunk_id})))
        return refs

    async def health_check(self) -> bool:
        try:
            _STORE.mkdir(parents=True, exist_ok=True)
            return True
        except Exception:
            return False
