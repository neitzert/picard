"""GitHub release body adapter -- stores chunks as draft release bodies.

Draft releases are not publicly visible. Each chunk creates one draft release
tagged picard-{token}. delete_chunk also removes the git tag.

Requires: aiohttp, a GitHub personal access token with repo scope.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "github-release-body"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API           = "https://api.github.com"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "2022-11-28"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GithubReleaseBodyAdapter(Adapter):

    def __init__(self, *, token: str = "", owner: str = "", repo: str = "") -> None:
        self._token = token
        self._owner = owner
        self._repo = repo
        self._reg: dict[str, str] = {}
        self._session = None

    def _releases_url(self) -> str:
        return f"{_API}/repos/{self._owner}/{self._repo}/releases"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=83,
            tags={"requires": "aiohttp,github-token-repo", "substrate": "github-draft-release-body"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._releases_url(), json={
            "tag_name": f"picard-{token}",
            "name": f"picard:{manifest_id}:{token}",
            "body": encoded_chunk,
            "draft": True,
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        release_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "release_id": release_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._releases_url()}/{loc['release_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["body"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        tok = loc["token"]
        self._reg.pop(tok, None)
        session = await self._get_session()
        ok = True
        async with session.delete(f"{self._releases_url()}/{loc['release_id']}") as resp:
            if resp.status not in (200, 204):
                ok = False
        tag_url = f"{_API}/repos/{self._owner}/{self._repo}/git/refs/tags/picard-{tok}"
        async with session.delete(tag_url) as resp:
            pass
        return ok

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    self._releases_url(),
                    params={"per_page": "100", "page": str(page)},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                if not data:
                    break
                for release in data:
                    name = release.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "release_id": release["id"],
                                                      "manifest": manifest_id}),
                            ))
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "release_id": 0, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
