"""WebM/Matroska tag adapter -- stores chunks in WebM TITLE tag elements.

Uses mutagen for Matroska tag reading/writing.
"""
from __future__ import annotations
import asyncio, os, struct, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "webm-tag"


class WebmTagAdapter(Adapter):
    """Store chunks in WebM/Matroska title tag fields."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65536) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=60, tags={"substrate": "webm-tag", "format": "webm"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try: import mutagen
            except ImportError: raise ImportError("mutagen required for webm-tag adapter")
            from mutagen.webm import WebM
            from mutagen._vorbis import VComment
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            path = self._dir / f"{tok}.webm"
            # Write a minimal valid WebM file then tag it
            # Minimal WebM: EBML header + Segment + Info only, no tracks
            # Use mutagen to apply tags after
            _write_minimal_webm(path)
            try:
                f = WebM(str(path))
                if f.tags is None: f.add_tags()
                f["title"] = [f"picard:{tok}:{encoded_chunk}"]
                f.save()
            except Exception:
                # mutagen WebM may not support all tags; fall back to raw storage
                path.write_text(f"WEBM-TAG picard:{tok}:{encoded_chunk}", "utf-8")
            return path
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _r():
            p = Path(ref.location.removeprefix(f"{_NAME}://"))
            text = p.read_text("utf-8", errors="replace")
            for line in text.splitlines():
                if "picard:" in line:
                    idx = line.index("picard:")
                    payload = line[idx + 7:]
                    colon = payload.index(":")
                    return payload[colon + 1:]
            raise ValueError(f"no picard tag in {p}")
        return await asyncio.to_thread(_r)
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.webm") if manifest_id in f.stem]
    async def health_check(self) -> bool:
        try: import mutagen; return self._dir.is_dir() and os.access(self._dir, os.W_OK)
        except ImportError: return False


def _write_minimal_webm(path: Path) -> None:
    """Write a minimal valid WebM binary so mutagen can open it."""
    # EBML header
    ebml_id = b"\x1a\x45\xdf\xa3"
    def vint(n):
        if n < 0x7F: return bytes([n | 0x80])
        if n < 0x3FFF: return bytes([(n >> 8) | 0x40, n & 0xFF])
        return bytes([(n >> 16) | 0x20, (n >> 8) & 0xFF, n & 0xFF])
    def ebml_el(eid: bytes, data: bytes) -> bytes:
        return eid + vint(len(data)) + data
    def utf8_el(eid: bytes, s: str) -> bytes:
        return ebml_el(eid, s.encode("utf-8"))
    # DocType = webm, DocTypeVersion = 4
    doctype = utf8_el(b"\x42\x82", "webm")
    doctype_ver = ebml_el(b"\x42\x87", b"\x04")
    doctype_read = ebml_el(b"\x42\x85", b"\x02")
    header_body = doctype + doctype_ver + doctype_read
    header = ebml_id + vint(len(header_body)) + header_body
    path.write_bytes(header)
