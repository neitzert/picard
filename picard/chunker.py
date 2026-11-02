"""Chunker — split ciphertext blocks into adapter-sized pieces.

Each chunk carries a small header so it can be independently verified
and reassembled without any external index.

Wire format (text-safe, designed for post bodies):

    PCHK:<version>:<manifest_id>:<block_index>:<chunk_index>:<total_chunks>:<base64url_payload>

Everything is ASCII-safe so it survives copy-paste, post bodies, and
text-only protocol fields.
"""

from __future__ import annotations

import base64
import math
from dataclasses import dataclass

_VERSION = 1
_HEADER_OVERHEAD = 64  # conservative estimate for the non-payload portion


@dataclass(frozen=True, slots=True)
class Chunk:
    """A single tagged chunk ready to be handed to an adapter."""

    version: int
    manifest_id: str
    block_index: int
    chunk_index: int
    total_chunks: int
    payload: bytes  # raw ciphertext slice

    def encode(self) -> str:
        """Serialize to the wire format string."""
        b64 = base64.urlsafe_b64encode(self.payload).decode("ascii")
        return (
            f"PCHK:{self.version}:{self.manifest_id}"
            f":{self.block_index}:{self.chunk_index}"
            f":{self.total_chunks}:{b64}"
        )

    @classmethod
    def decode(cls, text: str) -> "Chunk":
        """Deserialize a wire-format string back into a Chunk."""
        parts = text.strip().split(":")
        if len(parts) != 7 or parts[0] != "PCHK":
            raise ValueError(f"invalid chunk header: {text[:40]!r}")
        return cls(
            version=int(parts[1]),
            manifest_id=parts[2],
            block_index=int(parts[3]),
            chunk_index=int(parts[4]),
            total_chunks=int(parts[5]),
            payload=base64.urlsafe_b64decode(parts[6]),
        )


def chunkify(
    ciphertext: bytes,
    manifest_id: str,
    block_index: int,
    max_chunk_bytes: int,
) -> list[Chunk]:
    """Split *ciphertext* into chunks that each fit in *max_chunk_bytes*.

    *max_chunk_bytes* is the **total** encoded size limit (header +
    base64 payload) so the chunk is guaranteed to fit in a single
    adapter write.
    """
    # base64 expands 3 bytes → 4 chars; account for header overhead
    usable = max_chunk_bytes - _HEADER_OVERHEAD
    if usable <= 0:
        raise ValueError("max_chunk_bytes too small to fit any payload")
    # raw bytes we can pack per chunk (inverse of base64 expansion)
    raw_per_chunk = (usable * 3) // 4
    if raw_per_chunk <= 0:
        raise ValueError("max_chunk_bytes too small after base64 overhead")

    total = math.ceil(len(ciphertext) / raw_per_chunk) if ciphertext else 1
    chunks: list[Chunk] = []
    for i in range(total):
        start = i * raw_per_chunk
        end = start + raw_per_chunk
        chunks.append(
            Chunk(
                version=_VERSION,
                manifest_id=manifest_id,
                block_index=block_index,
                chunk_index=i,
                total_chunks=total,
                payload=ciphertext[start:end],
            )
        )
    return chunks


# A block is at most 64 MiB of plaintext split into chunks of at least a few
# hundred bytes, so this is far above anything legitimate and far below what
# would let a hostile backend make the client build a huge list.
MAX_CHUNKS_PER_BLOCK = 1 << 20


def reassemble(
    chunks: list[Chunk],
    *,
    expected_total: int | None = None,
    expected_block: int | None = None,
) -> bytes:
    """Reassemble the chunks of ONE block back into the original ciphertext.

    Chunks come from storage backends we do not trust, so nothing a chunk says
    about itself is believed: pass *expected_total* (the manifest's chunk count)
    and *expected_block* (the block being read) and every chunk must agree with
    them, belong to the same block, and any duplicate index must carry
    identical data. Raises ValueError otherwise,
    and when chunks are missing.
    """
    if not chunks:
        raise ValueError("no chunks to reassemble")
    first = chunks[0]
    total = expected_total if expected_total is not None else first.total_chunks
    if not 1 <= total <= MAX_CHUNKS_PER_BLOCK:
        raise ValueError(f"implausible chunk count: {total}")
    if expected_block is not None and first.block_index != expected_block:
        raise ValueError(
            f"chunks belong to block {first.block_index}, expected {expected_block}"
        )
    by_index: dict[int, Chunk] = {}
    for c in chunks:
        if c.manifest_id != first.manifest_id or c.block_index != first.block_index:
            raise ValueError("chunks belong to different blocks")
        if c.total_chunks != total:
            raise ValueError(
                f"chunk {c.chunk_index} claims {c.total_chunks} chunks, expected {total}"
            )
        if not 0 <= c.chunk_index < total:
            raise ValueError(f"chunk index {c.chunk_index} outside 0..{total - 1}")
        prev = by_index.get(c.chunk_index)
        if prev is not None and prev.payload != c.payload:
            raise ValueError(f"conflicting copies of chunk {c.chunk_index}")
        by_index[c.chunk_index] = c
    if len(by_index) != total:
        missing = [i for i in range(total) if i not in by_index]
        raise ValueError(f"missing chunk indices: {missing}")
    return b"".join(by_index[i].payload for i in range(total))
