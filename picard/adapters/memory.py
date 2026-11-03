"""In-memory adapter — stores chunks in a dict.  For tests only."""

from __future__ import annotations

import time
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk
from picard.envelope import extract_correlation_tag

_API_DOCS_URL  = "https://www.kernel.org/doc/html/latest/admin-guide/mm/"
_API_VERSION   = "kernel"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:cec62daf84e6263f"
_AUTH_TYPE     = "none"


class MemoryAdapter(Adapter):
    """Chunks live in ``self.store`` for the lifetime of the process."""

    def __init__(self, *, name: str = "memory", max_chunk_bytes: int = 1024) -> None:
        self.store: dict[str, str] = {}  # location -> encoded chunk
        self.written: dict[str, float] = {}  # location -> time written
        self._name = name
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self._name,
            max_chunk_bytes=self._max,
            persistent=False,
            ordered=True,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            chunk = Chunk.decode(encoded_chunk)
            loc = f"mem://{self._name}/{chunk.manifest_id}/{chunk.block_index}/{chunk.chunk_index}"
        except ValueError:
            try:
                tag = extract_correlation_tag(bytes.fromhex(encoded_chunk)).hex()
                loc = f"mem://{self._name}/_sealed/{tag}/{uuid.uuid4().hex}"
            except ValueError:
                loc = f"mem://{self._name}/{uuid.uuid4().hex}"
        self.store[loc] = encoded_chunk
        self.written[loc] = time.time()
        return StoredChunkRef(adapter_name=self._name, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        val = self.store.get(ref.location)
        if val is None:
            raise KeyError(f"chunk not found: {ref.location}")
        return val

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self.written.pop(ref.location, None)
        return self.store.pop(ref.location, None) is not None

    async def list_sealed(self, tags: Sequence[str]) -> Sequence[StoredChunkRef]:
        prefixes = tuple(f"mem://{self._name}/_sealed/{t.lower()}/" for t in tags)
        return [
            StoredChunkRef(adapter_name=self._name, location=loc)
            for loc in self.store
            if loc.startswith(prefixes)
        ]

    async def iter_chunks(self) -> Sequence[tuple[StoredChunkRef, float | None]]:
        return [
            (StoredChunkRef(adapter_name=self._name, location=loc), self.written.get(loc))
            for loc in list(self.store)
        ]

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"mem://{self._name}/{manifest_id}/"
        return [
            StoredChunkRef(adapter_name=self._name, location=loc)
            for loc in self.store
            if loc.startswith(prefix)
        ]

    async def health_check(self) -> bool:
        return True

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self.store.values())
        return {
            "used_bytes": used,
            "free_bytes": None,
            "total_bytes": None,
            "chunk_count": len(self.store),
        }
