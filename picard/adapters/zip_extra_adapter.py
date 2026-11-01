"""ZIP extra field adapter -- stores chunks in ZIP local file extra fields.

Each write_chunk creates a ZIP archive containing one empty file, with
chunk data stored in the local file header's extra field using a private
header ID (0x4321).  The archive is valid and any ZIP tool extracts it
normally (the extra field is silently ignored).

No external dependencies.
"""

from __future__ import annotations

import asyncio
import io
import struct
import uuid
import zipfile
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "zip-extra"
_API_DOCS_URL  = "https://www.pkware.com/documents/casestudies/APPNOTE.TXT"
_API_VERSION   = "6.3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b18c555450725993"
_AUTH_TYPE     = "none"
_EXTRA_HEADER_ID = 0x4321
_SENTINEL_FILENAME = "picard.dat"


def _build_zip(payload: bytes) -> bytes:
    extra_field = struct.pack("<HH", _EXTRA_HEADER_ID, len(payload)) + payload

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        info = zipfile.ZipInfo(_SENTINEL_FILENAME)
        info.extra = extra_field
        zf.writestr(info, b"")
    return buf.getvalue()


def _extract_payload(zip_bytes: bytes) -> bytes:
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        for info in zf.infolist():
            if info.filename == _SENTINEL_FILENAME:
                extra = info.extra
                i = 0
                while i < len(extra) - 4:
                    hid = struct.unpack("<H", extra[i : i + 2])[0]
                    hlen = struct.unpack("<H", extra[i + 2 : i + 4])[0]
                    if hid == _EXTRA_HEADER_ID:
                        return extra[i + 4 : i + 4 + hlen]
                    i += 4 + hlen
    raise ValueError("no PICARD extra field found in ZIP")


class ZipExtraAdapter(Adapter):
    """Store chunks in ZIP local file extra fields (header ID 0x4321)."""

    def __init__(
        self,
        output_dir: str | Path,
        *,
        max_chunk_bytes: int = 65531,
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
            tags={"substrate": "zip-extra-field", "format": "zip"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.zip"
            path.write_bytes(_build_zip(encoded_chunk.encode("utf-8")))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"zipxtra://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(ref.location.removeprefix("zipxtra://"))
        data = await asyncio.to_thread(path.read_bytes)
        return _extract_payload(data).decode("utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("zipxtra://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"zipxtra://{f}")
            for f in self._dir.glob("*.zip")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.zip"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
