"""
github-gist-note adapter -- stores chunks as GitHub Gist file contents.
"""
from __future__ import annotations
import aiohttp, json, os, uuid
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.registry import register_adapter

_NAME          = "github-gist-note"
_BASE          = "https://api.github.com"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "2022-11-28"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


@register_adapter
class GithubGistNoteAdapter(Adapter):
    """Stores PICARD chunks as GitHub Gist file contents."""

    def __init__(self, api_token: str = "") -> None:
        self._token = api_token or os.getenv(_TOKEN_ENV, "")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=65536, persistent=True,
            ordered=False, rate_limit_per_min=83,
            tags={"substrate": "saas", "category": "vcs"},
        )

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "X-GitHub-Api-Version": _API_VERSION,
            "Accept": "application/vnd.github+json",
        }

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._token:
            raise RuntimeError(f"{_TOKEN_ENV} not set")
        chunk_id = uuid.uuid4().hex
        filename = f"picard-{chunk_id}.txt"
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{_BASE}/gists",
                headers=self._headers(),
                json={
                    "description": "picard-chunk",
                    "public": False,
                    "files": {filename: {"content": encoded_chunk}},
                },
            ) as r:
                r.raise_for_status()
                data = await r.json()
        gist_id = data["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"id": gist_id, "filename": filename}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{_BASE}/gists/{loc['id']}",
                headers=self._headers(),
            ) as r:
                r.raise_for_status()
                data = await r.json()
        filename = loc.get("filename") or next(iter(data["files"]))
        return data["files"][filename]["content"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        try:
            async with aiohttp.ClientSession() as s:
                async with s.delete(
                    f"{_BASE}/gists/{loc['id']}",
                    headers=self._headers(),
                ) as r:
                    return r.status == 204
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    f"{_BASE}/gists",
                    headers=self._headers(),
                    params={"per_page": 100},
                ) as r:
                    if r.status >= 400:
                        return []
                    items = await r.json()
            for item in items:
                if item.get("description") != "picard-chunk":
                    continue
                for filename in item.get("files", {}):
                    if manifest_id in filename:
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"id": item["id"], "filename": filename}),
                        ))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            async with aiohttp.ClientSession() as s:
                async with s.get(
                    f"{_BASE}/user",
                    headers=self._headers(),
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as r:
                    return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        pass
