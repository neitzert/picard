"""Bear note adapter -- stores chunks via Bear x-callback-url on macOS.

Only available on macOS (Darwin).  Raises ImportError on other platforms.
"""

from __future__ import annotations

import json
import sys
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "bear-note"
_API_DOCS_URL  = "https://bear.app/faq/x-callback-url-scheme-documentation/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8de282a76fb28e46"
_AUTH_TYPE     = "api-key"

if sys.platform != "darwin":
    raise ImportError(
        "bear-note adapter is only available on macOS (darwin); "
        f"current platform is {sys.platform}"
    )


class BearNoteAdapter(Adapter):
    """Scatter chunks into Bear notes via x-callback-url on macOS."""

    def __init__(self, *, token: str = "", max_chunk_bytes: int = 65536) -> None:
        self._token = token
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "productivity", "platform": "bear", "os": "macos"},
        )

    async def _open_url(self, url: str) -> None:
        import subprocess
        subprocess.run(["open", url], check=False, capture_output=True)

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import urllib.parse
        note_id = uuid.uuid4().hex
        title = f"picard-{note_id[:8]}"
        params: dict = {
            "title": title,
            "text": encoded_chunk,
            "new_window": "no",
            "show_window": "no",
        }
        if self._token:
            params["token"] = self._token
        url = "bear://x-callback-url/create?" + urllib.parse.urlencode(params)
        await self._open_url(url)
        loc = json.dumps({"title": title, "note_id": note_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        raise KeyError(f"bear-note chunk not in cache: {ref.location}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._cache:
            return False
        self._cache.pop(ref.location)
        import urllib.parse
        title = json.loads(ref.location).get("title", "")
        params: dict = {"search": title}
        if self._token:
            params["token"] = self._token
        await self._open_url("bear://x-callback-url/trash?" + urllib.parse.urlencode(params))
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        return sys.platform == "darwin"
