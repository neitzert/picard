"""Coolify environment variable adapter -- stores chunks as application env vars.

Uses the Coolify v4 REST API to create/read/delete environment variables
on a Coolify application resource.

Requires: aiohttp
Env: COOLIFY_TOKEN, COOLIFY_URL, COOLIFY_APP_UUID
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "coolify-env"
_API_DOCS_URL  = "https://coolify.io/docs/api-reference/authorize"
_API_VERSION   = "v1"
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


class CoolifyEnvAdapter(Adapter):
    """Scatter chunks as Coolify application environment variables."""

    def __init__(
        self,
        token: str = "",
        server_url: str = "",
        app_uuid: str = "",
    ) -> None:
        self._token = token or os.environ.get("COOLIFY_TOKEN", "")
        self._url = (server_url or os.environ.get("COOLIFY_URL", "http://localhost:8000")).rstrip("/")
        self._app = app_uuid or os.environ.get("COOLIFY_APP_UUID", "")
        self._session = None

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _env_url(self, env_uuid: str = "") -> str:
        base = f"{self._url}/api/v1/applications/{self._app}/envs"
        return f"{base}/{env_uuid}" if env_uuid else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,coolify-token", "substrate": "coolify-env"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        key = f"PICARD_{mid[:8]}_{uuid.uuid4().hex[:8]}"
        sess = await self._sess()
        async with sess.post(
            self._env_url(),
            json={"key": key, "value": encoded_chunk, "is_preview": False},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        env_uuid = data.get("uuid", key)
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"uuid": env_uuid, "key": key, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.get(self._env_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        for env in data if isinstance(data, list) else []:
            if env.get("uuid") == loc["uuid"] or env.get("key") == loc["key"]:
                return env["value"]
        raise KeyError(f"Env var {loc['key']} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._env_url(loc["uuid"])) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"PICARD_{manifest_id[:8]}_"
        sess = await self._sess()
        async with sess.get(self._env_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for env in data if isinstance(data, list) else []:
            if env.get("key", "").startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({
                        "uuid": env.get("uuid", ""),
                        "key": env["key"],
                        "manifest": manifest_id,
                    }),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._url or not self._app:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._url}/api/v1/healthcheck") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
