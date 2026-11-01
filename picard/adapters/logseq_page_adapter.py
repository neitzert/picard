"""Logseq local page adapter -- stores chunks as Logseq local page files."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "logseq-page"
_API_DOCS_URL  = "https://docs.logseq.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class LogseqPageAdapter(Adapter):
    """Scatter chunks into Logseq local graph page files."""

    def __init__(
        self,
        graph_path: str = "",
        *,
        pages_subdir: str = "pages",
        max_chunk_bytes: int = 1048576,
    ) -> None:
        self._graph = Path(graph_path) if graph_path else Path.home() / "logseq-graph"
        self._pages_subdir = pages_subdir
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=1000,
            tags={"substrate": "productivity", "platform": "logseq"},
        )

    def _pages_dir(self) -> Path:
        p = self._graph / self._pages_subdir
        p.mkdir(parents=True, exist_ok=True)
        return p

    def _page_path(self, page_name: str) -> Path:
        return self._pages_dir() / f"{page_name}.md"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        page_name = f"picard-{uuid.uuid4().hex[:16]}"
        path = self._page_path(page_name)
        path.write_text(encoded_chunk, encoding="utf-8")
        loc = json.dumps({"path": str(path), "page_name": page_name})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        path = Path(json.loads(ref.location)["path"])
        if not path.exists():
            raise KeyError(f"logseq-page chunk not found: {path}")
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
            for p in self._pages_dir().glob("picard-*.md"):
                try:
                    content = p.read_text(encoding="utf-8")
                    if manifest_id in content:
                        refs.append(StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=json.dumps({"path": str(p), "page_name": p.stem}),
                        ))
                except Exception:
                    pass
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        try:
            self._pages_dir()
            return self._graph.exists()
        except Exception:
            return False
