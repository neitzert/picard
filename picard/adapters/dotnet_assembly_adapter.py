"""
dotnet-assembly adapter -- stores chunks as .NET AssemblyDescription attribute values.

In-process dict with stub file. pefile optional for real PE construction.
"""
from __future__ import annotations
import asyncio, json, os, uuid
from pathlib import Path
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "dotnet-assembly"


class DotnetAssemblyAdapter(Adapter):
    """Store chunks in .NET assembly description metadata (in-process + stub file)."""

    def __init__(self, storage_dir: str | Path = "", *, max_chunk_bytes: int = 65_536) -> None:
        if not storage_dir:
            storage_dir = Path.home() / ".picard" / "stego" / _NAME
        self._dir = Path(storage_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes
        self._store: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=self._max, persistent=True,
            ordered=False, rate_limit_per_min=60,
            tags={"substrate": "dotnet-metadata", "format": "dll"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from picard.chunker import Chunk
            c = Chunk.decode(encoded_chunk)
            tok = f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
        except Exception:
            tok = uuid.uuid4().hex
        self._store[tok] = encoded_chunk
        p = self._dir / f"{tok}.dotnet.json"
        payload = {"AssemblyDescription": encoded_chunk, "token": tok}
        await asyncio.to_thread(p.write_text, json.dumps(payload), "utf-8")
        return StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{tok}")

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        tok = ref.location.removeprefix(f"{_NAME}://")
        if tok in self._store:
            return self._store[tok]
        p = self._dir / f"{tok}.dotnet.json"
        data = json.loads(await asyncio.to_thread(p.read_text, "utf-8"))
        return data["AssemblyDescription"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        tok = ref.location.removeprefix(f"{_NAME}://")
        self._store.pop(tok, None)
        p = self._dir / f"{tok}.dotnet.json"
        try:
            p.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        results = [
            StoredChunkRef(adapter_name=_NAME, location=f"{_NAME}://{tok}")
            for tok in self._store if manifest_id in tok
        ]
        for p in self._dir.glob("*.dotnet.json"):
            if manifest_id in p.name:
                tok = p.stem.replace(".dotnet", "")
                loc = f"{_NAME}://{tok}"
                if not any(r.location == loc for r in results):
                    results.append(StoredChunkRef(adapter_name=_NAME, location=loc))
        return results

    async def health_check(self) -> bool:
        return self._dir.is_dir() and os.access(self._dir, os.W_OK)
