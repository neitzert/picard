"""
java-class-comment adapter -- stores chunks in Java class file SourceFile attribute.

Builds a minimal Java .class file with the chunk in the SourceFile attribute. Pure stdlib.
"""
from __future__ import annotations
import asyncio, os, struct, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "java-class-comment"

JAVA_MAGIC = 0xCAFEBABE
MAJOR_VERSION = 52
MINOR_VERSION = 0

ACC_PUBLIC = 0x0001
ACC_SUPER = 0x0020


def _utf8_info(s: str) -> bytes:
    encoded = s.encode("utf-8")
    return struct.pack(">BH", 1, len(encoded)) + encoded


def _class_info(idx: int) -> bytes:
    return struct.pack(">BH", 7, idx)


def _build_class(source_name: str) -> bytes:
    utf8_this = _utf8_info("PicardStub")
    utf8_obj = _utf8_info("java/lang/Object")
    utf8_src = _utf8_info(source_name)
    utf8_sf = _utf8_info("SourceFile")
    class_this = _class_info(1)
    class_super = _class_info(2)
    cp = [
        utf8_this,    # #1
        utf8_obj,     # #2
        utf8_src,     # #3 - our payload
        utf8_sf,      # #4 - "SourceFile"
        class_this,   # #5
        class_super,  # #6
    ]
    cp_count = len(cp) + 1
    cp_bytes = b"".join(cp)
    source_attr = struct.pack(">HHI", 4, 2, 3)
    header = struct.pack(">IHHH", JAVA_MAGIC, MINOR_VERSION, MAJOR_VERSION, cp_count)
    class_body = struct.pack(">HHHHHH", ACC_PUBLIC | ACC_SUPER, 5, 6, 0, 0, 0)
    attr_count = struct.pack(">H", 1)
    return header + cp_bytes + class_body + attr_count + source_attr


class JavaClassCommentAdapter(Adapter):
    """Store chunks as Java class SourceFile attribute values."""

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
            tags={"substrate": "bytecode-attribute", "format": "class"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w() -> Path:
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            binary = _build_class(encoded_chunk)
            p = self._dir / f"{tok}.class"
            p.write_bytes(binary)
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        data = await asyncio.to_thread(p.read_bytes)
        pos = 10
        cp_count = struct.unpack(">H", data[8:10])[0]
        entries = []
        for _ in range(cp_count - 1):
            tag = data[pos]; pos += 1
            if tag == 1:
                length = struct.unpack(">H", data[pos:pos+2])[0]; pos += 2
                entries.append(data[pos:pos+length].decode("utf-8")); pos += length
            elif tag == 7:
                entries.append(None); pos += 2
            else:
                entries.append(None); pos += 2
        for i, entry in enumerate(entries):
            if isinstance(entry, str) and entry.startswith("PCHK:"):
                return entry
        raise ValueError(f"no PCHK payload in {p}")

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
            for f in self._dir.glob("*.class")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
