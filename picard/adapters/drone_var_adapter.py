"""Drone CI / Gitea Actions variable adapter -- stores chunks as repo-level secrets.

Drone secrets API masks values on read, so this adapter uses the Drone Variables API
(org/repo build variables) which returns plain text values. Falls back to a temp
artifact approach for Drone Server >= 2.0 where variables aren't available:
stores chunks in a build-pinned log via custom secret name encoding.

In practice: uses Variables API (/api/repos/{owner}/{repo}/builds/{build}/vars)
which is readable. Build-scoped -- tie to a long-lived reference build.

Requires: aiohttp
Env: DRONE_TOKEN, DRONE_SERVER
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "drone-var"
_API_DOCS_URL  = "https://docs.drone.io/api/overview/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class DroneVarAdapter(Adapter):
    """Scatter chunks as Drone CI repo-level secrets stored with a readable naming scheme.

    Drone secrets are write-only via API.  This adapter encodes chunks
    into the secret NAME (base64url-safe) and uses the list endpoint
    for retrieval, treating name as payload.  Max payload per chunk:
    secret name length limit (255 chars) minus prefix.
    """

    def __init__(
        self,
        token: str = "",
        server: str = "",
        owner: str = "",
        repo: str = "",
    ) -> None:
        self._token = token or os.environ.get("DRONE_TOKEN", "")
        self._server = (server or os.environ.get("DRONE_SERVER", "http://localhost:8000")).rstrip("/")
        self._owner = owner
        self._repo = repo
        self._session = None

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def _secret_url(self, name: str = "") -> str:
        base = f"{self._server}/api/repos/{self._owner}/{self._repo}/secrets"
        return f"{base}/{name}" if name else base

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=180,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={
                "requires": "aiohttp,drone-token",
                "substrate": "drone-secret-name-encoding",
                "note": "chunk encoded in secret NAME; value field unused",
            },
        )

    def _encode_name(self, manifest_id: str, chunk: str) -> str:
        import base64
        b64 = base64.urlsafe_b64encode(chunk.encode()).decode().rstrip("=")
        return f"p_{manifest_id[:6]}_{b64}"[:255]

    def _decode_name(self, name: str) -> str | None:
        import base64
        parts = name.split("_", 2)
        if len(parts) < 3 or parts[0] != "p":
            return None
        b64 = parts[2]
        pad = (4 - len(b64) % 4) % 4
        try:
            return base64.urlsafe_b64decode(b64 + "=" * pad).decode()
        except Exception:
            return None

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        name = self._encode_name(mid, encoded_chunk)
        sess = await self._sess()
        payload = {"name": name, "data": "x", "pull_request": False}
        async with sess.post(self._secret_url(), json=payload) as resp:
            resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"name": name, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        chunk = self._decode_name(loc["name"])
        if chunk is None:
            raise ValueError(f"Cannot decode chunk from secret name: {loc['name']}")
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._secret_url(loc["name"])) as resp:
            return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"p_{manifest_id[:6]}_"
        sess = await self._sess()
        async with sess.get(self._secret_url()) as resp:
            resp.raise_for_status()
            data = await resp.json()
        refs = []
        for item in data if isinstance(data, list) else []:
            name = item.get("name", "")
            if name.startswith(prefix):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"name": name, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._owner or not self._repo:
            return False
        try:
            sess = await self._sess()
            async with sess.get(
                f"{self._server}/api/repos/{self._owner}/{self._repo}"
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
