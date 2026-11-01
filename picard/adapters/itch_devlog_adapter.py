"""itch.io devlog adapter -- stores chunks as devlog posts (drafts).

Requires: aiohttp, itch.io API key, game_id.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "itch-devlog"
_BASE = "https://itch.io"
_API_DOCS_URL  = "https://itch.io/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f99bae6577e30f21"
_AUTH_TYPE     = "api-key"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ItchDevlogAdapter(Adapter):
    """Stores chunks as draft devlog posts on itch.io."""

    def __init__(self, *, api_key: str = "", game_id: str = "") -> None:
        self._api_key = api_key
        self._game_id = game_id
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._api_key}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "itch-api-key,game-id",
                  "substrate": "itch-devlog-post"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/v1/games/{self._game_id}/posts",
            json={"body": encoded_chunk,
                  "title": f"picard-{token}",
                  "draft": True,
                  "tags": [f"picard-{manifest_id}"]},
        ) as resp:
            resp.raise_for_status()
            post_id = (await resp.json()).get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "post_id": post_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_BASE}/v1/posts/{loc['post_id']}") as resp:
            resp.raise_for_status()
            chunk = (await resp.json()).get("body", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(f"{_BASE}/v1/posts/{loc['post_id']}") as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(
                f"{_BASE}/v1/games/{self._game_id}/posts",
                params={"draft": "true", "page": 1},
            ) as resp:
                if resp.status != 200:
                    return refs
                posts = (await resp.json()).get("posts", [])
            for post in posts:
                title = post.get("title", "")
                body = post.get("body", "")
                if title.startswith("picard-") and _extract_manifest(body) == manifest_id:
                    tok = title[len("picard-"):]
                    self._reg[tok] = body
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "post_id": post.get("id", ""),
                                              "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/v1/me") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
