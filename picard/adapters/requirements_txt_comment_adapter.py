"""
requirements-txt-comment adapter -- stores chunks as Python requirements.txt # comment.

No external dependencies.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = 'requirements-txt-comment'
_EXT = 'txt'
_PREFIX = '# PICARD:'
_SUFFIX = ''


class RequirementsTxtCommentAdapter(Adapter):
    """Store chunks as Python requirements.txt # comment."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 1_048_576) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "file-comment", "format": _EXT},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.{_EXT}"
            line = _PREFIX + tok + ":" + encoded_chunk + _SUFFIX
            p.write_text(line + "\n", "utf-8")
            return p

        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(p.read_text, "utf-8")
        for line in text.splitlines():
            if _PREFIX not in line:
                continue
            after = line[line.index(_PREFIX) + len(_PREFIX):]
            if _SUFFIX and _SUFFIX in after:
                after = after[: after.index(_SUFFIX)]
            after = after.strip()
            if ":" in after:
                return after[after.index(":") + 1:]
        raise ValueError(f"no picard marker in {p}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
            for f in self._dir.glob(f"*.{_EXT}")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
