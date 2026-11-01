"""Travis CI environment variable adapter -- stores chunks as repo env vars.

Uses Travis CI v3 API. Public (non-secret) env vars are readable back.
Secret vars are masked -- this adapter always creates public=true vars.

Requires: aiohttp
Env: TRAVIS_TOKEN (API token from travis-ci.com settings)
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://api.travis-ci.com"
_API_DOCS_URL  = "https://developer.travis-ci.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8b2ea58edf9b9473"
_AUTH_TYPE     = "none"
_NAME = "travis-env"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class TravisEnvAdapter(Adapter):
    """Scatter chunks as Travis CI repo environment variables (public=true)."""

    def __init__(
        self,
        token: str = "",
        repo_slug: str = "",
        *,
        api_url: str = _API,
    ) -> None:
        self._token = token or os.environ.get("TRAVIS_TOKEN", "")
        self._slug = repo_slug
        self._api = api_url.rstrip("/")
        self._session = None

    def _headers(self) -> dict:
        return {
            "Travis-API-Version": "3",
            "Authorization": f"token {self._token}",
            "Content-Type": "application/json",
        }

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _slug_enc(self) -> str:
        return self._slug.replace("/", "%2F")

    def _env_url(self, var_id: str = "") -> str:
        base = f"{self._api}/repo/{self._slug_enc()}/env_var"
        return f"{base}/{var_id}" if var_id else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,travis-token", "substrate": "travis-ci-env"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8].upper()}_{uuid.uuid4().hex[:8].upper()}"
        sess = await self._sess()
        payload = {
            "env_var.name": key,
            "env_var.value": encoded_chunk,
            "env_var.public": True,
        }
        async with sess.post(self._env_url(), json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        var_id = data.get("id", key)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"id": var_id, "name": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._env_url(loc["id"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        val = data.get("value", "")
        if not val:
            raise ValueError(f"Travis env var {loc['name']} has no readable value")
        return val

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._env_url(loc["id"])) as resp:
            return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8].upper()}_"
        sess = await self._sess()
        async with sess.get(self._env_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for item in data.get("env_vars", []):
            if item.get("name", "").startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({
                        "id": item["id"],
                        "name": item["name"],
                        "manifest": manifest_id,
                    }),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._slug:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._api}/repo/{self._slug_enc()}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
