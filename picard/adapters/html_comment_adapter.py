"""HTML comment adapter -- stores chunks in HTML comment tokens.

Each carrier HTML file contains chunk data in a structured comment:
  <!-- picard:<manifest_token>:<base64_payload> -->

HTML comments are invisible in browsers and preserved by all parsers.

No external dependencies (stdlib).
"""

from __future__ import annotations

import asyncio
import base64
import json
import re
import uuid
from pathlib import Path
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "html-comment"

_COMMENT_RE = re.compile(r"<!-- picard:([^:]+):([A-Za-z0-9+/=]+) -->")

_HTML_TMPL = """<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>.</title></head>
<body>
<!-- picard:{token}:{b64} -->
</body>
</html>
"""


def _chunk_fid(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return f"{c.manifest_id}_{c.block_index}_{c.chunk_index}"
    except Exception:
        return uuid.uuid4().hex


def _manifest_token(encoded_chunk: str) -> str:
    try:
        from picard.chunker import Chunk
        c = Chunk.decode(encoded_chunk)
        return c.manifest_id
    except Exception:
        return "unknown"


class HtmlCommentAdapter(Adapter):
    """Store chunks in structured HTML comment tokens."""

    def __init__(self, output_dir: str | Path, *, max_chunk_bytes: int = 65_536) -> None:
        self._dir = Path(output_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._max = max_chunk_bytes

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"substrate": "html-comment-token", "format": "html"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        def _write():
            fid = _chunk_fid(encoded_chunk)
            token = _manifest_token(encoded_chunk)
            b64 = base64.b64encode(encoded_chunk.encode("utf-8")).decode("ascii")
            path = self._dir / f"{fid}.html"
            path.write_text(
                _HTML_TMPL.format(token=token, b64=b64), encoding="utf-8"
            )
            return path

        path = await asyncio.to_thread(_write)
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(path)}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        def _read():
            loc = json.loads(ref.location)
            path = Path(loc["path"])
            text = path.read_text(encoding="utf-8")
            m = _COMMENT_RE.search(text)
            if not m:
                raise ValueError("picard comment token not found in HTML")
            return base64.b64decode(m.group(2)).decode("utf-8")

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        path = Path(loc["path"])
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        results = []
        for f in self._dir.glob("*.html"):
            try:
                text = f.read_text(encoding="utf-8")
                m = _COMMENT_RE.search(text)
                if m and manifest_id in m.group(1):
                    results.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"path": str(f)})))
            except Exception:
                pass
        return results

    async def health_check(self) -> bool:
        return self._dir.is_dir()

    async def capacity(self) -> dict:
        files = list(self._dir.glob("*.html"))
        return {"chunk_count": len(files), "used_bytes": sum(f.stat().st_size for f in files)}
