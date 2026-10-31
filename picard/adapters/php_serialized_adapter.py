"""
php-serialized adapter -- stores chunks in PHP serialized object properties.

Generates valid PHP serialize() output format. Pure stdlib.
"""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "php-serialized"


def _php_string(s: str) -> str:
    b = s.encode("utf-8")
    return f's:{len(b)}:"{s}";'


def _php_serialize(obj: dict) -> str:
    props = "".join(
        _php_string(k) + _php_string(v)
        for k, v in obj.items()
    )
    return f"O:12:\"PicardStub\":{len(obj)}:{{{props}}}"


class PhpSerializedAdapter(Adapter):
    """Store chunks in PHP serialized object picard_chunk property."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_536) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=120,
            tags={"substrate": "serialization-field", "format": "php"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            content = _php_serialize({"picard_token": tok, "picard_chunk": encoded_chunk})
            p = self._dir / f"{tok}.phps"
            p.write_text(content, "utf-8")
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        text = await asyncio.to_thread(p.read_text, "utf-8")
        marker = 's:12:"picard_chunk";'
        if marker in text:
            after = text[text.index(marker) + len(marker):]
            if after.startswith("s:"):
                colon2 = after.index(":", 2)
                length = int(after[2:colon2])
                return after[colon2 + 2:colon2 + 2 + length]
        raise ValueError(f"no picard_chunk in {p}")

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
            for f in self._dir.glob("*.phps")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
