"""Storyblok space adapter -- stores chunks inside nested component blocks.

Distinct from storyblok-story: this adapter stores the chunk as a rich-text
component array in the story body, not a flat field. The component name is
picard_block with a text property carrying the encoded chunk.

Requires: aiohttp, Storyblok management API token, space_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "storyblok-space"
_BASE = "https://mapi.storyblok.com/v1"
_API_DOCS_URL  = "https://www.storyblok.com/docs/api/content-delivery/v2"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e66fd5c0ac2da717"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class StoryblokSpaceAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        space_id: str = "",
        folder_id: int = 0,
    ) -> None:
        self._api_token = api_token
        self._space_id = space_id
        self._folder_id = folder_id
        self._reg: dict[str, str] = {}
        self._session = None

    def _stories_url(self) -> str:
        return f"{_BASE}/spaces/{self._space_id}/stories"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._api_token,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=131072,
            persistent=True,
            ordered=False,
            rate_limit_per_min=120,
            tags={"requires": "aiohttp,storyblok-token", "substrate": "storyblok-story-block"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload: dict = {
            "story": {
                "name": f"picard-{token}",
                "slug": f"picard-{token}",
                "content": {
                    "component": "picard_block",
                    "text": encoded_chunk,
                    "manifest_id": manifest_id,
                    "token": token,
                    "body": [
                        {
                            "component": "picard_chunk",
                            "text": encoded_chunk,
                            "_uid": uuid.uuid4().hex,
                        }
                    ],
                },
            }
        }
        if self._folder_id:
            payload["story"]["parent_id"] = self._folder_id
        async with session.post(self._stories_url(), json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        story_id = str(data.get("story", {}).get("id", ""))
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
        chunk = data.get("story", {}).get("content", {}).get("text", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._stories_url()}/{loc['story_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        prefix = f"picard-"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    self._stories_url(),
                    params={"starts_with": prefix, "per_page": 100, "page": page},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                stories = data.get("stories", [])
                if not stories:
                    break
                for story in stories:
                    content = story.get("content", {})
                    if content.get("manifest_id") == manifest_id:
                        tok = content.get("token", "")
                        if tok and tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({
                                    "token": tok,
                                    "story_id": str(story.get("id", "")),
                                    "manifest": manifest_id,
                                }),
                            ))
                if len(stories) < 100:
                    break
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "story_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token or not self._space_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/spaces/{self._space_id}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
