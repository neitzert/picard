"""Diaspora* post adapter -- stores chunks as private posts.

Requires: aiohttp, Diaspora pod URL, OAuth access_token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "diaspora-post"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DiasporaPostAdapter(Adapter):
    """Stores chunks as Diaspora* posts (private, tagged)."""

    def __init__(self, *, pod_url: str = "", access_token: str = "") -> None:
        self._base = pod_url.rstrip("/")
        self._token = access_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._token}",
                         "Content-Type": "application/json",
                         "Accept": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=2048, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "diaspora-pod-url,access-token",
                  "substrate": "diaspora-post"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        body = f"#picard_{manifest_id} {encoded_chunk}"
        async with session.post(
            f"{self._base}/api/v1/posts",
            json={"body": body, "public": False, "aspects": ["private"]},
        ) as resp:
            resp.raise_for_status()
            post_id = (await resp.json()).get("guid", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "guid": post_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v1/posts/{loc['guid']}") as resp:
            resp.raise_for_status()
            body = (await resp.json()).get("body", "")
        prefix = f"#picard_{loc['manifest']} "
        chunk = body[len(prefix):] if body.startswith(prefix) else body
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(f"{self._base}/api/v1/posts/{loc['guid']}") as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/posts",
                params={"tag": f"picard_{manifest_id}", "per_page": "50"},
            ) as resp:
                if resp.status == 200:
                    posts = await resp.json()
                    prefix = f"#picard_{manifest_id} "
                    for post in posts:
                        body = post.get("body", "")
                        if body.startswith(prefix):
                            chunk = body[len(prefix):]
                            tok = uuid.uuid4().hex[:16]
                            self._reg[tok] = chunk
                            refs.append(StoredChunkRef(adapter_name=_NAME,
                                location=json.dumps({"token": tok, "guid": post.get("guid", ""),
                                                      "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/info") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
