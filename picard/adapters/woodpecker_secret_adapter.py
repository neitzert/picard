"""Woodpecker CI adapter -- stores chunks in organization secrets."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "woodpecker-secret"
_API_DOCS_URL  = "https://woodpecker-ci.org/docs/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class WoodpeckerSecretAdapter(Adapter):
    def __init__(self, server: str = "", token: str = "", owner: str = "", repo: str = "", org: str = "", server_url: str = "", max_chunk_bytes: int = 4096) -> None:
        self._server = (server or server_url).rstrip("/")
        self._token = token
        self._owner = owner
        self._repo = repo
        self._org = org or owner
        self._max = max_chunk_bytes
        self._session = None

    def _encode_name(self, manifest_id: str, chunk: str) -> str:
        import base64
        b64 = base64.urlsafe_b64encode(chunk.encode()).decode().rstrip("=")
        return f"picard_{manifest_id[:8]}_{b64[:48]}"

    def _decode_name(self, name: str) -> str | None:
        import base64
        parts = name.split("_", 2)
        if len(parts) != 3 or parts[0] != "picard":
            return None
        try:
            b64 = parts[2]
            padding = 4 - len(b64) % 4
            if padding != 4:
                b64 += "=" * padding
            return base64.urlsafe_b64decode(b64).decode()
        except Exception:
            return None

    async def _sess(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "woodpecker-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid
        secret_name = f"picard_{uuid.uuid4().hex[:12]}"
        s = await self._sess()
        async with s.post(f"{self._server}/api/orgs/{self._org}/secrets", json={"name": secret_name, "value": encoded_chunk, "events": ["push"]}) as r:
            r.raise_for_status()
        loc = json.dumps({"secret_name": secret_name, "chunk": encoded_chunk})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        return loc.get("chunk", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        s = await self._sess()
        async with s.delete(f"{self._server}/api/orgs/{self._org}/secrets/{loc['secret_name']}") as r:
            return r.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{self._server}/api/user") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
