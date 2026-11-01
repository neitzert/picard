"""Castopod episode adapter -- stores chunks in podcast episode descriptions.

Requires: aiohttp, Castopod instance URL, username, password, podcast_id.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "castopod-episode"
_API_DOCS_URL  = "https://docs.castopod.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2c9574dfffb2dbef"
_AUTH_TYPE     = "basic"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CastopodEpisodeAdapter(Adapter):
    """Stores chunks as Castopod podcast episode descriptions."""

    def __init__(self, *, api_url: str = "", username: str = "",
                 password: str = "", podcast_id: str = "") -> None:
        self._base = api_url.rstrip("/")
        self._username = username
        self._password = password
        self._podcast_id = podcast_id
        self._session = None
        self._jwt: str | None = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _get_jwt(self) -> str:
        if not self._jwt:
            session = await self._get_session()
            async with session.post(
                f"{self._base}/api/v1/auth/login",
                json={"username": self._username, "password": self._password},
            ) as resp:
                resp.raise_for_status()
                self._jwt = (await resp.json()).get("token", "")
        return self._jwt

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=4096, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "castopod-url,username,password,podcast-id",
                  "substrate": "castopod-episode"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        jwt = await self._get_jwt()
        session = await self._get_session()
        title = f"picard-{token}"
        async with session.post(
            f"{self._base}/api/v1/podcasts/{self._podcast_id}/episodes",
            json={"title": title, "description": encoded_chunk,
                  "slug": f"picard-{token[:8]}", "audio_file_url": "",
                  "picard_manifest": manifest_id},
            headers={"Authorization": f"Bearer {jwt}"},
        ) as resp:
            resp.raise_for_status()
            ep_id = (await resp.json()).get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "episode_id": ep_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        jwt = await self._get_jwt()
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/v1/podcasts/{self._podcast_id}/episodes/{loc['episode_id']}",
            headers={"Authorization": f"Bearer {jwt}"},
        ) as resp:
            resp.raise_for_status()
            chunk = (await resp.json()).get("description", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            jwt = await self._get_jwt()
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/v1/podcasts/{self._podcast_id}/episodes/{loc['episode_id']}",
                headers={"Authorization": f"Bearer {jwt}"},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            jwt = await self._get_jwt()
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    f"{self._base}/api/v1/podcasts/{self._podcast_id}/episodes",
                    params={"page": str(page), "per_page": "50"},
                    headers={"Authorization": f"Bearer {jwt}"},
                ) as resp:
                    if resp.status != 200:
                        break
                    items = (await resp.json()).get("items", [])
                if not items:
                    break
                for ep in items:
                    title = ep.get("title", "")
                    if not title.startswith("picard-"):
                        continue
                    token = title[len("picard-"):]
                    desc = ep.get("description", "")
                    if _extract_manifest(desc) == manifest_id:
                        self._reg[token] = desc
                        refs.append(StoredChunkRef(adapter_name=_NAME,
                            location=json.dumps({"token": token, "episode_id": ep["id"],
                                                  "manifest": manifest_id})))
                page += 1
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/ping") as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
