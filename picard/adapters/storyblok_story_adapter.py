"""Storyblok story adapter -- stores chunks as Storyblok stories.

Uses the Management API. Requires a picard_chunk component with a data field.
Requires: aiohttp, a management token, space ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "storyblok-story"
_MAPI = "https://mapi.storyblok.com/v1"

_API_DOCS_URL  = "https://www.storyblok.com/docs/api/management"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d9d054823adf0da0"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class StoryblokStoryAdapter(Adapter):

    def __init__(self, *, management_token: str = "", space_id: str = "") -> None:
        self._management_token = management_token
        self._space_id = space_id
        self._reg: dict[str, str] = {}
        self._session = None

    def _stories_url(self) -> str:
        return f"{_MAPI}/spaces/{self._space_id}/stories"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._management_token,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=524288,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,storyblok-management-token",
                  "substrate": "storyblok-story-content"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._stories_url(), json={"story": {
            "name": f"picard:{manifest_id}:{token}",
            "slug": f"picard-{token}",
            "content": {"component": "picard_chunk", "data": encoded_chunk},
        }}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        story_id = data["story"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "story_id": story_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._stories_url()}/{loc['story_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["story"]["content"]["data"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._stories_url()}/{loc['story_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    self._stories_url(),
                    params={"search_term": prefix, "per_page": "100", "page": str(page)},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                stories = data.get("stories", [])
                if not stories:
                    break
                for story in stories:
                    name = story.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "story_id": story["id"],
                                                      "manifest": manifest_id}),
                            ))
                total = data.get("total", 0)
                if page * 100 >= total:
                    break
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "story_id": 0, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._management_token or not self._space_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_MAPI}/spaces/{self._space_id}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
