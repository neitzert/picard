"""TAR PAX extended header adapter -- stores chunks in TAR PAX headers.

Each write_chunk creates a TAR archive (POSIX.1-2001 pax format) with
chunk data stored as a PAX extended header attribute named "PICARD.chunk".
TAR extractors ignore unknown extended header keywords.

No external dependencies (uses stdlib tarfile).
"""

from __future__ import annotations

import asyncio
import io
import tarfile
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "tar-pax"
_API_DOCS_URL  = "https://pubs.opengroup.org/onlinepubs/9699919799/utilities/pax.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:11be47452804e51a"
_AUTH_TYPE     = "none"
_PAX_KEY = "PICARD.chunk"


def _build_tar(payload: str) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:") as tf:
        empty = io.BytesIO(b"")
        info = tarfile.TarInfo(name="picard.dat")
        info.size = 0
        info.pax_headers = {_PAX_KEY: payload}
        tf.addfile(info, empty)
    return buf.getvalue()


def _extract_payload(tar_bytes: bytes) -> str:
    with tarfile.open(fileobj=io.BytesIO(tar_bytes), mode="r:") as tf:
        for member in tf.getmembers():
            if _PAX_KEY in member.pax_headers:
                return member.pax_headers[_PAX_KEY]
    raise ValueError("no PICARD.chunk PAX header found in TAR")


class TarPaxAdapter(Adapter):
    """Store chunks in TAR PAX extended header attributes."""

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
            tags={"substrate": "tar-pax-header", "format": "tar"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                fid = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except (ValueError, Exception):
                fid = uuid.uuid4().hex
            path = self._dir / f"{fid}.tar"
            path.write_bytes(_build_tar(encoded_chunk))
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=f"tarpax://{path}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            path = Path(ref.location.removeprefix("tarpax://"))
            data = path.read_bytes()
            return _extract_payload(data)

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(ref.location.removeprefix("tarpax://"))
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"tarpax://{f}")
            for f in self._dir.glob("*.tar")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        import os
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        files = list(self._dir.glob("*.tar"))
        usage = shutil.disk_usage(self._dir)
        return {
            "used_bytes": sum(f.stat().st_size for f in files),
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": len(files),
        }
