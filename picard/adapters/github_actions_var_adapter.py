"""GitHub Actions Variables adapter -- stores chunks as repo-level Actions variables.

Uses the GitHub REST API Variables endpoint (not Secrets -- values are readable).
Each variable name is prefixed PICARD_ and includes a manifest-scoped token.

Requires: aiohttp
Env: GITHUB_TOKEN with repo scope
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API           = "https://api.github.com"
_NAME          = "github-actions-var"
_TOKEN_ENV     = "GITHUB_TOKEN"
_API_DOCS_URL  = "https://docs.github.com/en/rest"
_API_VERSION   = "2022-11-28"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class GitHubActionsVarAdapter(Adapter):
    """Scatter chunks as GitHub Actions repository variables."""

    def __init__(
        self,
        token: str = "",
        owner: str = "",
        repo: str = "",
        *,
        api_url: str = _API,
    ) -> None:
        self._token = token or os.environ.get("GITHUB_TOKEN", "")
        self._owner = owner
        self._repo = repo
        self._api = api_url.rstrip("/")
        self._session = None

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _var_url(self, var_name: str = "") -> str:
        base = f"{self._api}/repos/{self._owner}/{self._repo}/actions/variables"
        return f"{base}/{var_name}" if var_name else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=48_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=83,
            tags={"requires": "aiohttp,github-token", "substrate": "github-actions-variables"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8].upper()}_{uuid.uuid4().hex[:8].upper()}"
        sess = await self._sess()
        payload = {"name": key, "value": encoded_chunk}
        async with sess.post(self._var_url(), json=payload) as resp:
            if resp.status == 422:
                async with sess.patch(self._var_url(key), json=payload) as r2:
                    r2.raise_for_status()
            elif resp.status not in (201, 204):
                resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"var": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._var_url(loc["var"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._var_url(loc["var"])) as resp:
            return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8].upper()}_"
        sess = await self._sess()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with sess.get(
                self._var_url(), params={"per_page": 100, "page": page}
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
            items = data.get("variables", [])
            if not items:
                break
            for v in items:
                if v["name"].startswith(prefix):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"var": v["name"], "manifest": manifest_id}),
                    ))
            if len(items) < 100:
                break
            page += 1
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._owner or not self._repo:
            return False
        try:
            sess = await self._sess()
            async with sess.get(
                f"{self._api}/repos/{self._owner}/{self._repo}"
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
