"""Buildkite build metadata adapter -- stores chunks as build meta-data key/value pairs.

Uses the Buildkite REST API to set/get/delete build meta-data entries.
Meta-data keys are scoped to a specific build run.

Requires: aiohttp
Env: BUILDKITE_TOKEN (API access token)
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API = "https://api.buildkite.com/v2"
_API_DOCS_URL  = "https://buildkite.com/docs/apis/rest-api"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"
_NAME = "buildkite-meta"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class BuildkiteMetaAdapter(Adapter):
    """Scatter chunks as Buildkite build meta-data entries."""

    def __init__(
        self,
        token: str = "",
        org_slug: str = "",
        pipeline_slug: str = "",
        build_number: str = "",
        *,
        api_url: str = _API,
    ) -> None:
        self._token = token or os.environ.get("BUILDKITE_TOKEN", "")
        self._org = org_slug
        self._pipeline = pipeline_slug
        self._build = build_number
        self._api = api_url.rstrip("/")
        self._session = None

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _meta_url(self, key: str = "") -> str:
        base = (
            f"{self._api}/organizations/{self._org}"
            f"/pipelines/{self._pipeline}"
            f"/builds/{self._build}/meta-data"
        )
        return f"{base}/{key}" if key else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=100_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,buildkite-token", "substrate": "buildkite-meta"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"picard:{mid[:8]}:{uuid.uuid4().hex[:8]}"
        sess = await self._sess()
        async with sess.post(
            self._meta_url(), json={"key": key, "value": encoded_chunk}
        ) as resp:
            resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"key": key, "manifest": mid, "build": self._build}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._meta_url(loc["key"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data["value"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._meta_url(loc["key"])) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard:{manifest_id[:8]}:"
        sess = await self._sess()
        async with sess.get(self._meta_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for item in data if isinstance(data, list) else []:
            k = item.get("key", "")
            if k.startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"key": k, "manifest": manifest_id, "build": self._build}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._org:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._api}/organizations/{self._org}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
