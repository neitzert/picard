"""Obsidian local vault note adapter -- stores chunks as local Obsidian vault files."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "obsidian-note"
_API_DOCS_URL  = "https://help.obsidian.md/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class ObsidianNoteAdapter(Adapter):
    """Scatter chunks into Obsidian local vault markdown files."""

    def __init__(
        self,
        vault_path: str = "",
        *,
        subfolder: str = "picard",
        max_chunk_bytes: int = 1048576,
    ) -> None:
        self._vault = Path(vault_path) if vault_path else Path.home() / "Documents" / "Obsidian"
        self._subfolder = subfolder
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "productivity", "platform": "obsidian"},
        )

    def _note_dir(self) -> Path:
        p = self._vault / self._subfolder
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _note_path(self, chunk_id: str) -> Path:
        return self._note_dir() / f"{chunk_id}.md"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        path = self._note_path(chunk_id)
        path.write_text(encoded_chunk, encoding="utf-8")
        loc = json.dumps({"path": str(path), "chunk_id": chunk_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(json.loads(ref.location)["path"])
        if not path.exists():
            raise KeyError(f"obsidian-note chunk not found: {path}")
        return path.read_text(encoding="utf-8")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            path = Path(json.loads(ref.location)["path"])
            if path.exists():
                path.unlink()
                return True
            return False
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        try:
            for p in self._note_dir().glob("*.md"):
                try:
                    content = p.read_text(encoding="utf-8")
                    if manifest_id in content:
                        chunk_id = p.stem
                        refs.append(StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=json.dumps({"path": str(p), "chunk_id": chunk_id}),
                        ))
                except Exception:
                    pass
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        try:
            self._note_dir()
            return self._vault.exists()
        except Exception:
            return False
