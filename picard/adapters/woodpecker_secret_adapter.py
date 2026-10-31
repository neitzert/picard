"""Woodpecker CI secret adapter -- stores chunks in org/repo secret name encoding.

Woodpecker's secret values are write-only (not returned by GET).
This adapter uses the same name-encoding trick as drone_var: payload goes
into the secret name as base64url. List endpoint returns names.

Requires: aiohttp
Env: WOODPECKER_TOKEN, WOODPECKER_SERVER
"""
from __future__ import annotations

import base64
import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "woodpecker-secret"


def _manifest_id(encoded: str) -> str:
    try:
        parts = encoded.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return "default"


class WoodpeckerSecretAdapter(Adapter):
    """Scatter chunks as Woodpecker CI repo secret NAME fields (base64url encoded)."""

    def __init__(
        self,
        token: str = "",
        server: str = "",
        owner: str = "",
        repo: str = "",
    ) -> None:
        self._token = token or os.environ.get("WOODPECKER_TOKEN", "")
        self._server = (server or os.environ.get("WOODPECKER_SERVER", "http://localhost:8000")).rstrip("/")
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

    def _url(self, name: str = "") -> str:
        base = f"{self._server}/api/repos/{self._owner}/{self._repo}/secrets"
        return f"{base}/{name}" if name else base

    def _encode_name(self, mid: str, chunk: str) -> str:
        b64 = base64.urlsafe_b64encode(chunk.encode()).decode().rstrip("=")
        return f"p_{mid[:6]}_{b64}"[:255]

    def _decode_name(self, name: str) -> str | None:
        parts = name.split("_", 2)
        if len(parts) < 3 or parts[0] != "p":
            return None
        b64 = parts[2]
        pad = (4 - len(b64) % 4) % 4
        try:
            return base64.urlsafe_b64decode(b64 + "=" * pad).decode()
        except Exception:
            return None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=180,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={
                "requires": "aiohttp,woodpecker-token",
                "substrate": "woodpecker-secret-name-encoding",
                "note": "chunk encoded in secret name; value unused",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        mid = _manifest_id(encoded_chunk)
        name = self._encode_name(mid, encoded_chunk)
        sess = await self._sess()
        async with sess.post(
            self._url(), json={"name": name, "value": "placeholder", "events": ["push"]}
        ) as resp:
            resp.raise_for_status()
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"name": name, "manifest": mid}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        decoded = self._decode_name(loc["name"])
        if decoded is None:
            raise ValueError(f"Cannot decode chunk from name: {loc['name']}")
        return decoded

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        sess = await self._sess()
        async with sess.delete(self._url(loc["name"])) as resp:
            return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        prefix = f"p_{manifest_id[:6]}_"
        sess = await self._sess()
        async with sess.get(self._url()) as resp:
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
        if not self._token or not self._server:
            return False
        try:
            sess = await self._sess()
            async with sess.get(f"{self._server}/api/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
