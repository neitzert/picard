"""
python-pyc adapter -- stores chunks in Python .pyc file source path field.

Encodes the chunk as the source filename in the pyc header. Pure stdlib.
"""
from __future__ import annotations
import asyncio, importlib.util, marshal, os, struct, sys, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "python-pyc"


def _pyc_magic() -> bytes:
    return importlib.util.MAGIC_NUMBER


def _build_pyc(source_name: str) -> bytes:
    magic = _pyc_magic()
    code = compile("pass", source_name, "exec")
    code_bytes = marshal.dumps(code)
    if sys.version_info >= (3, 8):
        header = magic + b"\x00" * 4 + struct.pack("<II", 0, 0)
    else:
        header = magic + b"\x00" * 4 + struct.pack("<I", 0)
    return header + code_bytes


class PythonPycAdapter(Adapter):
    """Store chunks in Python .pyc source filename field."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_535) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "bytecode-filename", "format": "pyc"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            binary = _build_pyc(encoded_chunk)
            p = self._dir / f"{tok}.pyc"
            p.write_bytes(binary)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = await asyncio.to_thread(p.read_bytes)
        header_size = 16 if sys.version_info >= (3, 8) else 12
        code = marshal.loads(data[header_size:])
        return code.co_filename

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
            for f in self._dir.glob("*.pyc")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
