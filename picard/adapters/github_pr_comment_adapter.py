"""GitHub PR comment adapter -- stores chunks as issue/PR comments.

Each chunk is posted as a comment on a specific PR. The chunk data is hidden
in an HTML comment prefix so the comment renders as just metadata to viewers.

Requires: aiohttp, a GitHub token with repo scope, owner, repo, pr_number.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "github-pr-comment"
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


class GithubPrCommentAdapter(Adapter):

    def __init__(
        self,
        *,
        token: str = "",
        owner: str = "",
        repo: str = "",
        pr_number: int = 0,
    ) -> None:
        self._token = token
        self._owner = owner
        self._repo = repo
        self._pr_number = pr_number
        self._reg: dict[str, str] = {}
        self._session = None

    def _comments_url(self) -> str:
        return f"{_API}/repos/{self._owner}/{self._repo}/issues/{self._pr_number}/comments"

    def _comment_url(self, comment_id: int) -> str:
        return f"{_API}/repos/{self._owner}/{self._repo}/issues/comments/{comment_id}"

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
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=83,
            tags={"requires": "aiohttp,github-token-repo", "substrate": "github-pr-comment"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        body = f"<!-- picard:{manifest_id}:{token} -->\n{encoded_chunk}"
        async with session.post(self._comments_url(), json={"body": body}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        comment_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "comment_id": comment_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(self._comment_url(loc["comment_id"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        body = data["body"]
        lines = body.splitlines()
        chunk = "\n".join(lines[1:]) if lines and lines[0].startswith("<!-- picard:") else body
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(self._comment_url(loc["comment_id"])) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        search = f"<!-- picard:{manifest_id}:"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    self._comments_url(),
                    params={"per_page": "100", "page": str(page)},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                if not data:
                    break
                for comment in data:
                    body = comment.get("body", "")
                    if body.startswith(search):
                        first_line = body.splitlines()[0]
                        tok = first_line.split(":")[3].rstrip(" -->")
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "comment_id": comment["id"],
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
                    location=json.dumps({"token": token, "comment_id": 0, "manifest": manifest_id}),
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
