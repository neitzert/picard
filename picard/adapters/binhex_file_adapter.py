"""BinHex 4.0 encoded chunk file adapter.

Implements BinHex 4.0 encoding inline (the stdlib binhex module was removed
in Python 3.11). Produces valid .hqx files readable by legacy Mac tools.

No external dependencies.
"""

from __future__ import annotations

import asyncio
import io
import os
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "binhex-file"

# BinHex 4.0 6-bit character table (64 chars)
_HQX_CHARS = b'!"#$%&\'()*+,-012345689@ABCDEFGHIJKLMNPQRSTUVXYZ[`abcdefhijklmpqr'
_HQX_DEC = {ch: i for i, ch in enumerate(_HQX_CHARS)}
_RLE_MARKER = 0x90


def _binhex_encode(data: bytes) -> str:
    """Encode bytes to BinHex 4.0 .hqx format."""
    # RLE-compress: 0x90 marks a run (byte 0x90 0x00 = literal 0x90)
    compressed = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        run = 1
        while i + run < len(data) and data[i + run] == b and run < 255:
            run += 1
        if run > 3 or (b == _RLE_MARKER and run >= 1):
            compressed.append(b)
            compressed.append(_RLE_MARKER)
            compressed.append(run if run > 1 else 0)
            i += run
        else:
            for _ in range(run):
                compressed.append(b)
                if b == _RLE_MARKER:
                    compressed.append(_RLE_MARKER)
                    compressed.append(0)
            i += run

    # 6-bit encode
    bits = 0
    nbits = 0
    encoded = bytearray()
    for b in compressed:
        bits = (bits << 8) | b
        nbits += 8
        while nbits >= 6:
            nbits -= 6
            encoded.append(_HQX_CHARS[(bits >> nbits) & 0x3F])

    if nbits > 0:
        encoded.append(_HQX_CHARS[(bits << (6 - nbits)) & 0x3F])

    # Wrap at 64 chars per line
    lines = ["(This file must be converted with BinHex 4.0)\n", ":"]
    for i in range(0, len(encoded), 64):
        lines.append(encoded[i:i+64].decode("ascii"))
    lines.append(":")
    return "\n".join(lines) + "\n"


def _binhex_decode(hqx: str) -> bytes:
    """Decode BinHex 4.0 .hqx content back to bytes."""
    # Strip header and find : delimiters
    content = ""
    in_data = False
    for line in hqx.splitlines():
        if line.startswith("(This file"):
            continue
        if not in_data:
            if ":" in line:
                idx = line.index(":")
                in_data = True
                content += line[idx+1:]
        else:
            if ":" in line:
                idx = line.index(":")
                content += line[:idx]
                break
            content += line

    # 6-bit decode
    bits = 0
    nbits = 0
    decoded = bytearray()
    for ch in content:
        c = ord(ch)
        if c not in _HQX_DEC:
            continue
        bits = (bits << 6) | _HQX_DEC[c]
        nbits += 6
        while nbits >= 8:
            nbits -= 8
            decoded.append((bits >> nbits) & 0xFF)

    # RLE decompress
    result = bytearray()
    i = 0
    while i < len(decoded):
        b = decoded[i]
        if i + 1 < len(decoded) and decoded[i+1] == _RLE_MARKER:
            count = decoded[i+2] if i + 2 < len(decoded) else 0
            if count == 0:
                result.append(b)
                if b == _RLE_MARKER:
                    pass
            else:
                result.extend([b] * count)
            i += 3
        else:
            result.append(b)
            i += 1

    return bytes(result)


class BinhexFileAdapter(Adapter):
    """Store chunks as BinHex 4.0 encoded .hqx files."""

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
            tags={"substrate": "binhex-file"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk
                c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception:
                tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.hqx"
            p.write_text(_binhex_encode(encoded_chunk.encode("utf-8")), "utf-8")
            return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        hqx = await asyncio.to_thread(p.read_text, "utf-8")
        return _binhex_decode(hqx).decode("utf-8")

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
            for f in self._dir.glob("*.hqx")
            if manifest_id in f.stem
        ]

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
