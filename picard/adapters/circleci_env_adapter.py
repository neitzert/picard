"""CircleCI environment variable adapter -- stores chunks as project env vars.

Uses the CircleCI v2 API to create/read/delete project-level environment variables.
CircleCI env var values ARE readable via the API (unlike secrets).

Requires: aiohttp
Env: CIRCLECI_TOKEN with project write access
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://circleci.com/api/v2"
_NAME          = "circleci-env"
_API_DOCS_URL  = "https://circleci.com/docs/api/v2/"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:329d86db84418b3b"
_AUTH_TYPE     = "api-key"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class CircleCIEnvAdapter(Adapter):
    """Scatter chunks as CircleCI project environment variables."""

    def __init__(
        self,
        token: str = "",
        project_slug: str = "",
        *,
        api_url: str = _API,
    ) -> None:
        self._token = token or os.environ.get("CIRCLECI_TOKEN", "")
        self._slug = project_slug
        self._api = api_url.rstrip("/")
        self._session = None

    def _headers(self) -> dict:
        return {
            "Circle-Token": self._token,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _env_url(self, var_name: str = "") -> str:
        base = f"{self._api}/project/{self._slug}/envvar"
        return f"{base}/{var_name}" if var_name else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,circleci-token", "substrate": "circleci-env"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8].upper()}_{uuid.uuid4().hex[:8].upper()}"
        sess = await self._sess()
        async with sess.post(
            self._env_url(), json={"name": key, "value": encoded_chunk}
        ) as resp:
            resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"var": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._env_url(loc["var"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._env_url(loc["var"])) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8].upper()}_"
        sess = await self._sess()
        refs: list[StoredChunkRef] = []
        url: str | None = self._env_url()
        while url:
            async with sess.get(url) as resp:
                resp.raise_for_status()
                data = await resp.json()
            for item in data.get("items", []):
                if item["name"].startswith(prefix):
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"var": item["name"], "manifest": manifest_id}),
                    ))
            token = data.get("next_page_token")
            url = (self._env_url() + f"?page-token={token}") if token else None
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._slug:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._api}/project/{self._slug}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
