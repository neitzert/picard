"""Woodpecker CI adapter -- stores chunks in organization secrets."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "woodpecker-secret"


class WoodpeckerSecretAdapter(Adapter):
    def __init__(self, server_url: str = "", token: str = "", org: str = "", max_chunk_bytes: int = 4096) -> None:
        self._server = server_url.rstrip("/")
        self._token = token
        self._org = org
        self._max = max_chunk_bytes
        self._session = None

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
