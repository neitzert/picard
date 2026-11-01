"""BookWyrm shelf adapter -- stores chunks as book review content.

Requires: aiohttp, BookWyrm API URL, api_token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bookwyrm-shelf"
_API_DOCS_URL  = "https://docs.joinbookwyrm.com/api.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BookwyrmShelfAdapter(Adapter):
    """Stores chunks as BookWyrm book reviews."""

    def __init__(self, *, api_url: str = "", api_token: str = "") -> None:
        self._base = api_url.rstrip("/")
        self._api_token = api_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Token {self._api_token}",
                         "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=8192, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "bookwyrm-url,api-token",
                  "substrate": "bookwyrm-review"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        async with session.post(
            f"{self._base}/api/v1/reviews/",
            json={"name": f"picard-{token}",
                  "content": encoded_chunk,
                  "rating": 5,
                  "book": 1,
                  "picard_manifest": manifest_id},
        ) as resp:
            resp.raise_for_status()
            review_id = (await resp.json()).get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "review_id": review_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/v1/reviews/{loc['review_id']}/",
        ) as resp:
            resp.raise_for_status()
            chunk = (await resp.json()).get("content", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/v1/reviews/{loc['review_id']}/",
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/reviews/",
                params={"page_size": 50},
            ) as resp:
                if resp.status != 200:
                    return refs
                items = (await resp.json()).get("results", [])
            for item in items:
                name = item.get("name", "")
                content = item.get("content", "")
                if name.startswith("picard-") and _extract_manifest(content) == manifest_id:
                    tok = name[len("picard-"):]
                    self._reg[tok] = content
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "review_id": item.get("id", ""),
                                              "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/instance/") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
