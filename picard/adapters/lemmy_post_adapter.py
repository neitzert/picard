"""Lemmy post adapter -- stores chunks as posts in a Lemmy community.

Each chunk becomes a post; the title carries "picard:<manifest_id>:<token>"
and the body contains the encoded chunk.

Requires: aiohttp, Lemmy instance URL, username, password, community name.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "lemmy-post"
_API_DOCS_URL  = "https://join-lemmy.org/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class LemmyPostAdapter(Adapter):
    """Stores chunks as posts in a Lemmy community."""

    def __init__(self, *, instance_url: str = "", username: str = "",
                 password: str = "", community_name: str = "picard_storage") -> None:
        self._base = instance_url.rstrip("/")
        self._username = username
        self._password = password
        self._community = community_name
        self._session = None
        self._jwt: str | None = None
        self._community_id: int | None = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Content-Type": "application/json"})
        return self._session

    async def _get_jwt(self) -> str:
        if not self._jwt:
            session = await self._get_session()
            async with session.post(f"{self._base}/api/v3/user/login",
                                    json={"username_or_email": self._username,
                                          "password": self._password}) as resp:
                resp.raise_for_status()
                self._jwt = (await resp.json())["jwt"]
        return self._jwt

    async def _get_community_id(self) -> int:
        if self._community_id is not None:
            return self._community_id
        jwt = await self._get_jwt()
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v3/community",
                               params={"name": self._community},
                               headers={"Authorization": f"Bearer {jwt}"}) as resp:
            resp.raise_for_status()
            self._community_id = (await resp.json())["community_view"]["community"]["id"]
        return self._community_id

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=1024, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "lemmy-instance-url,username,password",
                  "substrate": "lemmy-post"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        jwt = await self._get_jwt()
        community_id = await self._get_community_id()
        session = await self._get_session()
        async with session.post(f"{self._base}/api/v3/post",
                                json={"name": f"picard:{manifest_id}:{token}",
                                      "body": encoded_chunk,
                                      "community_id": community_id, "nsfw": False},
                                headers={"Authorization": f"Bearer {jwt}"}) as resp:
            resp.raise_for_status()
            post_id = (await resp.json())["post_view"]["post"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "post_id": post_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        jwt = await self._get_jwt()
        session = await self._get_session()
        async with session.get(f"{self._base}/api/v3/post",
                               params={"id": str(loc["post_id"])},
                               headers={"Authorization": f"Bearer {jwt}"}) as resp:
            resp.raise_for_status()
            chunk = (await resp.json())["post_view"]["post"].get("body", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            jwt = await self._get_jwt()
            session = await self._get_session()
            async with session.post(f"{self._base}/api/v3/post/delete",
                                    json={"post_id": loc["post_id"], "deleted": True},
                                    headers={"Authorization": f"Bearer {jwt}"}) as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[int] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            jwt = await self._get_jwt()
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(f"{self._base}/api/v3/post/list",
                                       params={"community_name": self._community,
                                               "limit": "50", "page": str(page),
                                               "sort": "New"},
                                       headers={"Authorization": f"Bearer {jwt}"}) as resp:
                    if resp.status != 200:
                        break
                    posts = (await resp.json()).get("posts", [])
                if not posts:
                    break
                for pv in posts:
                    post = pv["post"]
                    pid = post["id"]
                    title = post.get("name", "")
                    if title.startswith(prefix) and pid not in seen:
                        tok = title[len(prefix):]
                        seen.add(pid)
                        body = post.get("body", "")
                        self._reg[tok] = body
                        refs.append(StoredChunkRef(adapter_name=_NAME,
                            location=json.dumps({"token": tok, "post_id": pid,
                                                  "manifest": manifest_id})))
                page += 1
        except Exception:
            pass
        seen_toks = {json.loads(r.location)["token"] for r in refs}
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen_toks:
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "post_id": -1,
                                          "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._username:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v3/site") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
