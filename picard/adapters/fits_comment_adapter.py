from __future__ import annotations

"""FITS comment adapter -- stores chunks in FITS COMMENT keyword cards. Pure stdlib."""

import json
import os
import struct
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "fits-comment"
_API_DOCS_URL  = "https://fits.gsfc.nasa.gov/fits_standard.html"
_API_VERSION   = "4.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:910729a85fc208a9"
_AUTH_TYPE     = "none"
_CARD_LEN = 80
_BLOCK_LEN = 2880


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _write_fits(path: Path, encoded_chunk: str) -> None:
    seg_size = 62
    segments = [encoded_chunk[i:i + seg_size] for i in range(0, len(encoded_chunk), seg_size)]
    cards: list[bytes] = []
    mandatory = [
        "SIMPLE  =                    T / conforms to FITS standard",
        "BITPIX  =                    8 / bits per data pixel",
        "NAXIS   =                    0 / no data axes",
    ]
    for m in mandatory:
        cards.append(m[:_CARD_LEN].ljust(_CARD_LEN).encode("ascii"))
    for seg in segments:
        card = f"COMMENT   PICARD:{seg}"
        cards.append(card[:_CARD_LEN].ljust(_CARD_LEN).encode("ascii"))
    cards.append(("END" + " " * (_CARD_LEN - 3)).encode("ascii"))
    header = b"".join(cards)
    remainder = len(header) % _BLOCK_LEN
    if remainder:
        header += b" " * (_BLOCK_LEN - remainder)
    path.write_bytes(header)


def _read_fits(path: Path) -> str:
    data = path.read_bytes()
    parts = []
    for i in range(0, len(data), _CARD_LEN):
        card = data[i:i + _CARD_LEN].decode("ascii", errors="replace")
        if card.startswith("COMMENT") and "PICARD:" in card:
            idx = card.index("PICARD:")
            parts.append(card[idx + 7:].rstrip())
    return "".join(parts)


class FitsCommentAdapter(Adapter):
    def __init__(self, output_dir: str | Path | None = None) -> None:
        self._dir = Path(output_dir or os.path.expanduser("~/.picard/science/fits-comment"))
        self._dir.mkdir(parents=True, exist_ok=True)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            tags={"substrate": "fits-comment-card", "format": "fits"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        fid = _chunk_fid(encoded_chunk)
        path = self._dir / f"{fid}.fits"
        _write_fits(path, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return _read_fits(Path(json.loads(ref.location)["path"]))

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        path = Path(json.loads(ref.location)["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for f in self._dir.glob("*.fits"):
            if manifest_id in f.stem:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
        return refs

    async def health_check(self) -> bool:
        return self._dir.is_dir()
