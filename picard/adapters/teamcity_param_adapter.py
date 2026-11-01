"""TeamCity build configuration parameter adapter -- stores chunks as config params.

Uses the TeamCity REST API to set/read typed string parameters on a build configuration.
Parameters are persisted in the build config and readable without authentication if the
server allows guest access, or via token auth.

Requires: aiohttp
Env: TEAMCITY_TOKEN, TEAMCITY_URL
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "teamcity-param"

_API_DOCS_URL  = "https://www.jetbrains.com/help/teamcity/rest-api.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:57611d7f6cf3aabf"
_AUTH_TYPE     = "bearer"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class TeamCityParamAdapter(Adapter):
    """Scatter chunks as TeamCity build configuration string parameters."""

    def __init__(
        self,
        url: str = "",
        token: str = "",
        build_type_id: str = "",
    ) -> None:
        self._url = (url or os.environ.get("TEAMCITY_URL", "http://localhost:8111")).rstrip("/")
        self._token = token or os.environ.get("TEAMCITY_TOKEN", "")
        self._build_type = build_type_id
        self._session = None

    def _headers(self) -> dict:
        h = {"Accept": "application/json", "Content-Type": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _param_url(self, param_name: str = "") -> str:
        base = f"{self._url}/app/rest/buildTypes/id:{self._build_type}/parameters"
        return f"{base}/{param_name}" if param_name else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=64_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,teamcity-token", "substrate": "teamcity-param"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"picard.{mid[:8]}.{uuid.uuid4().hex[:8]}"
        sess = await self._sess()
        async with sess.put(
            self._param_url(key),
            json={"name": key, "value": encoded_chunk, "type": {"rawValue": "text"}},
        ) as resp:
            resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"param": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._param_url(loc["param"])) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return data.get("value", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._param_url(loc["param"])) as resp:
            return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"picard.{manifest_id[:8]}."
        sess = await self._sess()
        async with sess.get(self._param_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for item in data.get("property", []):
            name = item.get("name", "")
            if name.startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"param": name, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._url or not self._build_type:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._url}/app/rest/server") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
