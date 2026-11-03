"""Filesystem adapter — stores chunks as individual files on disk.

Useful for local testing with persistent state across runs without
needing any external service.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk
from picard.envelope import extract_correlation_tag

_API_DOCS_URL  = "https://pubs.opengroup.org/onlinepubs/9699919799/functions/open.html"
_API_VERSION   = "posix"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:c9f3518139550e5c"
_AUTH_TYPE     = "none"


class FilesystemAdapter(Adapter):
    """Each chunk becomes a small text file under *root_dir*."""

    def __init__(
        self,
        root_dir: str | Path,
        *,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._root = Path(root_dir)
        self._root.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name="filesystem",
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=True,
        )

    def _chunk_path(self, manifest_id: str, block_index: int, chunk_index: int) -> Path:
        d = self._root / manifest_id
        d.mkdir(parents=True, exist_ok=True)
        return d / f"b{block_index}_c{chunk_index}.pchk"

    @staticmethod
    def _tag_of(encoded_chunk: str) -> str | None:
        """The correlation tag (hex) of a sealed envelope, or None if this is not one."""
        try:
            return extract_correlation_tag(bytes.fromhex(encoded_chunk)).hex()
        except ValueError:
            return None

    def _opaque_path(self, encoded_chunk: str) -> Path:
        """Sealed chunks carry no manifest or block numbers, so they are filed by content hash,
        in a directory named for their correlation tag. The tag is already visible in the
        envelope; the directory only lets list_sealed() find a put's chunks without opening
        every file."""
        d = self._root / "_sealed"
        tag = self._tag_of(encoded_chunk)
        if tag is not None:
            d = d / tag
        d.mkdir(parents=True, exist_ok=True)
        return d / (hashlib.sha256(encoded_chunk.encode("utf-8")).hexdigest()[:40] + ".pchk")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            chunk = Chunk.decode(encoded_chunk)
        except ValueError:
            # not a PCHK string: a sealed envelope (key ring) or another opaque payload
            p = self._opaque_path(encoded_chunk)
        else:
            p = self._chunk_path(chunk.manifest_id, chunk.block_index, chunk.chunk_index)
        p.write_text(encoded_chunk, encoding="utf-8")
        loc = str(p.resolve())
        return StoredChunkRef(adapter_name="filesystem", location=loc)

    def _check_path(self, p: Path) -> None:
        resolved = p.resolve()
        if not resolved.is_relative_to(self._root.resolve()):
            raise ValueError(f"path escapes root: {p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location)
        self._check_path(p)
        if not p.is_file():
            raise FileNotFoundError(f"chunk file not found: {ref.location}")
        return p.read_text(encoding="utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location)
        self._check_path(p)
        if p.is_file():
            p.unlink()
            return True
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        d = self._root / manifest_id
        if not d.is_dir():
            return []
        return [
            StoredChunkRef(adapter_name="filesystem", location=str(f.resolve()))
            for f in sorted(d.glob("*.pchk"))
        ]

    async def list_sealed(self, tags: Sequence[str]) -> Sequence[StoredChunkRef]:
        sealed = self._root / "_sealed"
        if not sealed.is_dir():
            return []
        wanted = {t.lower() for t in tags}
        found: list[Path] = []
        for tag in sorted(wanted):
            d = sealed / tag
            if d.is_dir() and d.resolve().is_relative_to(sealed.resolve()):
                found.extend(sorted(d.glob("*.pchk")))
        # chunks written before the tag directories existed sit directly in _sealed/
        for f in sorted(sealed.glob("*.pchk")):
            try:
                if self._tag_of(f.read_text(encoding="utf-8")) in wanted:
                    found.append(f)
            except OSError:
                continue
        return [StoredChunkRef(adapter_name="filesystem", location=str(f.resolve())) for f in found]

    async def iter_chunks(self) -> Sequence[tuple[StoredChunkRef, float | None]]:
        out: list[tuple[StoredChunkRef, float | None]] = []
        for f in sorted(self._root.rglob("*.pchk")):
            try:
                mtime = f.stat().st_mtime
            except OSError:
                continue
            out.append((StoredChunkRef(adapter_name="filesystem", location=str(f.resolve())), mtime))
        return out

    async def health_check(self) -> bool:
        return self._root.is_dir() and os.access(self._root, os.W_OK)

    async def capacity(self) -> dict[str, int | None]:
        import shutil
        usage = shutil.disk_usage(self._root)
        chunk_count = 0
        used = 0
        for f in self._root.rglob("*.pchk"):
            chunk_count += 1
            used += f.stat().st_size
        return {
            "used_bytes": used,
            "free_bytes": usage.free,
            "total_bytes": usage.total,
            "chunk_count": chunk_count,
        }
