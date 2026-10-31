"""Morse code encoded chunk file adapter. No external dependencies."""
from __future__ import annotations
import asyncio, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "morse-code-file"

_ENC = {
    '0':'-----','1':'.----','2':'..---','3':'...--','4':'....-',
    '5':'.....','6':'-....','7':'--...','8':'---..','9':'----.',
    'A':'.-','B':'-...','C':'-.-.','D':'-..','E':'.','F':'..-.','G':'--.','H':'....','I':'..','J':'.---',
    'K':'-.-','L':'.-..','M':'--','N':'-.','O':'---','P':'.--.','Q':'--.-','R':'.-.','S':'...','T':'-',
    'U':'..-','V':'...-','W':'.--','X':'-..-','Y':'-.--','Z':'--..',
}
_DEC = {v: k for k, v in _ENC.items()}


def _encode(text: str) -> str:
    result = []
    for ch in text:
        if ch in _ENC:
            result.append(_ENC[ch])
        elif ch == " ":
            result.append("/")
        else:
            result.append(f"[{ord(ch):02x}]")
    return " ".join(result)


def _decode(morse: str) -> str:
    result = []
    for tok in morse.split():
        if tok == "/":
            result.append(" ")
        elif tok.startswith("[") and tok.endswith("]"):
            result.append(chr(int(tok[1:-1], 16)))
        else:
            result.append(_DEC.get(tok, "?"))
    return "".join(result)


class MorseCodeFileAdapter(Adapter):
    """Store chunks as Morse code text files."""
    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65536) -> None:
        if not storage_dir: storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir); self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False,
            rate_limit_per_min=120, tags={"substrate": "morse-code-file"})
    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _w():
            try:
                from picard.chunker import Chunk; c = Chunk.decode(encoded_chunk)
                tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
            except Exception: tok = uuid.uuid4().hex
            p = self._dir / f"{tok}.morse"
            p.write_text(_encode(encoded_chunk), "utf-8"); return p
        p = await asyncio.to_thread(_w)
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{p}")
    async def read_chunk(self, ref: StoredChunkRef) -> str:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        return _decode(await asyncio.to_thread(p.read_text, "utf-8"))
    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        p = Path(ref.location.removeprefix(f"{_NAME}://"))
        try: p.unlink(); return True
        except FileNotFoundError: return False
    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{f}")
                for f in self._dir.glob("*.morse") if manifest_id in f.stem]
    async def health_check(self) -> bool: return self._dir.is_dir() and os.access(self._dir, os.W_OK)
