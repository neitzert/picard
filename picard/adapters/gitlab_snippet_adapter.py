"""GitLab snippet adapter -- stores chunks in snippet file content."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "gitlab-snippet"
_API_DOCS_URL  = "https://docs.gitlab.com/ee/api/rest/"
_API_VERSION   = "v4"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a89de69a8c48abca"
_AUTH_TYPE     = "bearer"


class GitLabSnippetAdapter(Adapter):
    def __init__(self, access_token: str = "", base_url: str = "https://gitlab.com", max_chunk_bytes: int = 65536) -> None:
        self._token = access_token
        self._base = base_url.rstrip("/")
        self._max = max_chunk_bytes
        self._session = None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"PRIVATE-TOKEN": self._token, "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "gitlab-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        async with s.post(f"{self._base}/api/v4/snippets", json={"title": f"picard-{token}", "visibility": "private", "files": [{"file_path": "chunk.txt", "content": encoded_chunk}]}) as r:
            r.raise_for_status()
            data = await r.json()
            snippet_id = data["id"]
        loc = json.dumps({"snippet_id": snippet_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.get(f"{self._base}/api/v4/snippets/{loc['snippet_id']}/files/main/chunk.txt/raw") as r:
            r.raise_for_status()
            return await r.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{self._base}/api/v4/snippets/{loc['snippet_id']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        s = await self._sess()
        refs: list[StoredChunkRef] = []
        async with s.get(f"{self._base}/api/v4/snippets?per_page=100") as r:
            if r.status != 200:
                return refs
            snippets = await r.json()
        for sn in snippets:
            if manifest_id in (sn.get("title") or ""):
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"snippet_id": sn["id"]})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._base}/api/v4/user") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
