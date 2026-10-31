"""bunny-stream adapter -- stores chunks in Bunny.net Stream video title/caption.

Requires: aiohttp
Credentials: BUNNYNET_API_KEY, BUNNYNET_LIBRARY_ID
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bunny-stream"
_BASE = "https://video.bunnycdn.com/library"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BunnyStreamAdapter(Adapter):
    """Store chunks embedded in Bunny.net Stream video titles."""

    def __init__(
        self,
        *,
        api_key: str = "",
        library_id: str = "",
    ) -> None:
        self._key = api_key or os.getenv("BUNNYNET_API_KEY", "")
        self._lib = library_id or os.getenv("BUNNYNET_LIBRARY_ID", "")

    def _headers(self) -> dict:
        return {"AccessKey": self._key, "Content-Type": "application/json"}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=500,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "bunny-stream", "type": "cdn-video"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        # Store the chunk in the video title field (title has generous limits).
        # We create a minimal video entry and embed the chunk data in title.
        title = f"picard:{manifest_id}:{encoded_chunk}"
        url = f"{_BASE}/{self._lib}/videos"
        body = {"title": title}
        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=body, headers=self._headers()) as resp:
                resp.raise_for_status()
                data = await resp.json()
        video_id = data["guid"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"video_id": video_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        video_id = json.loads(ref.location)["video_id"]
        url = f"{_BASE}/{self._lib}/videos/{video_id}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                resp.raise_for_status()
                data = await resp.json()
        title = data.get("title", "")
        # title format: "picard:{manifest_id}:{encoded_chunk}"
        parts = title.split(":", 2)
        if len(parts) == 3 and parts[0] == "picard":
            return parts[2]
        raise ValueError(f"unexpected title format for video {video_id}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        video_id = json.loads(ref.location)["video_id"]
        url = f"{_BASE}/{self._lib}/videos/{video_id}"
        async with aiohttp.ClientSession() as session:
            async with session.delete(url, headers=self._headers()) as resp:
                return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        refs = []
        page = 1
        search = f"picard:{manifest_id}:"
        async with aiohttp.ClientSession() as session:
            while True:
                url = f"{_BASE}/{self._lib}/videos"
                params = {"page": page, "itemsPerPage": 100, "search": search}
                async with session.get(url, params=params, headers=self._headers()) as resp:
                    resp.raise_for_status()
                    data = await resp.json()
                items = data.get("items", [])
                for item in items:
                    if item.get("title", "").startswith(search):
                        refs.append(
                            StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"video_id": item["guid"]}),
                            )
                        )
                if len(items) < 100:
                    break
                page += 1
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp

            url = f"{_BASE}/{self._lib}/videos"
            params = {"page": 1, "itemsPerPage": 1}
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, headers=self._headers()) as resp:
                    return resp.status == 200
        except Exception:
            return False
