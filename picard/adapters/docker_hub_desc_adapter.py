"""Docker Hub repository description adapter -- stores chunks in repo description fields.

Requires: aiohttp, Docker Hub username and password/token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "docker-hub-desc"
_BASE = "https://hub.docker.com/v2"
_API_DOCS_URL  = "https://docs.docker.com/engine/api/"
_API_VERSION   = "v1.47"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:77e490d69eb473dd"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DockerHubDescAdapter(Adapter):

    def __init__(self, *, username: str = "", password: str = "",
                 repository_prefix: str = "picard-chunk") -> None:
        self._username = username
        self._password = password
        self._prefix = repository_prefix
        self._jwt: str | None = None
        self._reg: dict[str, str] = {}

    async def _get_jwt(self) -> str:
        import aiohttp
        async with aiohttp.ClientSession() as s:
            async with s.post(f"{_BASE}/users/login/", json={
                "username": self._username,
                "password": self._password,
            }) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data["token"]

    async def _headers(self) -> dict:
        if not self._jwt:
            self._jwt = await self._get_jwt()
        return {
            "Authorization": f"JWT {self._jwt}",
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "docker-hub-repo-description", "requires": "dockerhub-credentials"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        repo_name = f"{self._prefix}-{token}"
        hdrs = await self._headers()
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.post(f"{_BASE}/repositories/", json={
                "namespace": self._username,
                "name": repo_name,
                "description": encoded_chunk,
                "full_description": f"picard manifest: {manifest_id}",
                "is_private": True,
            }) as resp:
                resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "repo": repo_name, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        hdrs = await self._headers()
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.get(
                f"{_BASE}/repositories/{self._username}/{loc['repo']}/"
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        chunk = data.get("description", "")
        if not chunk:
            raise KeyError(f"docker-hub-desc chunk not found: {token}")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        import aiohttp
        hdrs = await self._headers()
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.delete(
                f"{_BASE}/repositories/{self._username}/{loc['repo']}/"
            ) as resp:
                return resp.status in (204, 202, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._username:
            return []
        import aiohttp
        hdrs = await self._headers()
        refs = []
        try:
            async with aiohttp.ClientSession(headers=hdrs) as s:
                async with s.get(
                    f"{_BASE}/repositories/{self._username}/?page_size=100"
                ) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()
            for repo in data.get("results", []):
                desc = repo.get("description", "")
                full_desc = repo.get("full_description", "")
                if manifest_id in full_desc:
                    repo_name = repo["name"]
                    token = repo_name.removeprefix(self._prefix + "-")
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps(
                            {"token": token, "repo": repo_name, "manifest": manifest_id}
                        ),
                    ))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._username or not self._password:
            return False
        try:
            self._jwt = await self._get_jwt()
            return bool(self._jwt)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        self._jwt = None
