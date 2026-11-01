"""GitLab wiki adapter -- stores chunks as GitLab wiki pages.

Each write_chunk creates a wiki page at picard/{manifest_id}/{token} with the
chunk as page content. Works with gitlab.com or self-hosted GitLab instances.

Requires: aiohttp, a GitLab private token (read_repository + write_repository scope).
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence
from urllib.parse import quote

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "gitlab-wiki"
_DEFAULT_BASE  = "https://gitlab.com/api/v4"
_API_DOCS_URL  = "https://docs.gitlab.com/ee/api/rest/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a89de69a8c48abca"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GitlabWikiAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        project_id: str = "",
        base_url: str = _DEFAULT_BASE,
    ) -> None:
        self._api_token = api_token
        self._project_id = project_id
        self._base_url = base_url.rstrip("/")
        self._reg: dict[str, str] = {}
        self._session = None

    def _wikis_url(self) -> str:
        return f"{self._base_url}/projects/{self._project_id}/wikis"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "PRIVATE-TOKEN": self._api_token,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1048576,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,gitlab-token", "substrate": "gitlab-wiki-page"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._wikis_url(), json={
            "title": f"picard/{manifest_id}/{token}",
            "content": encoded_chunk,
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        slug = data["slug"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "slug": slug, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        slug_enc = quote(loc["slug"], safe="")
        async with session.get(f"{self._wikis_url()}/{slug_enc}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["content"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        slug_enc = quote(loc["slug"], safe="")
        async with session.delete(f"{self._wikis_url()}/{slug_enc}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard/{manifest_id}/"
        try:
            session = await self._get_session()
            async with session.get(
                self._wikis_url(),
                params={"search": f"picard/{manifest_id}/"},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for page in data:
                        slug = page.get("slug", "")
                        if slug.startswith(prefix):
                            tok = slug[len(prefix):]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "slug": slug,
                                                          "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "slug": f"picard/{manifest_id}/{token}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
