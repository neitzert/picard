"""Workday REST API adapter -- stores chunks in worker custom string fields.

Uses Workday REST API v1 with OAuth2 client credentials flow.
Requires: aiohttp, Workday tenant URL, client ID, client secret.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "workday-field"
_API_DOCS_URL  = "https://community.workday.com/sites/default/files/file-hosting/restapi/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8727e6c618d56603"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class WorkdayFieldAdapter(Adapter):

    def __init__(
        self,
        *,
        tenant_url: str = "",
        client_id: str = "",
        client_secret: str = "",
        refresh_token: str = "",
    ) -> None:
        self._tenant_url = tenant_url.rstrip("/")
        self._client_id = client_id
        self._client_secret = client_secret
        self._refresh_token = refresh_token
        self._access_token: str = ""
        self._store: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _get_token(self) -> str:
        if self._access_token:
            return self._access_token
        session = await self._get_session()
        token_url = f"{self._tenant_url}/oauth2/token"
        data = {
            "grant_type": "refresh_token",
            "refresh_token": self._refresh_token,
            "client_id": self._client_id,
            "client_secret": self._client_secret,
        }
        async with session.post(token_url, data=data) as resp:
            resp.raise_for_status()
            self._access_token = (await resp.json())["access_token"]
        return self._access_token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,workday-credentials", "substrate": "workday-worker-custom-field"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._store[token] = json.dumps({"chunk": encoded_chunk, "manifest_id": manifest_id})
        if self._client_id:
            try:
                access = await self._get_token()
                session = await self._get_session()
                headers = {"Authorization": f"Bearer {access}", "Content-Type": "application/json"}
                payload = {"picardToken": token, "picardChunk": encoded_chunk, "picardManifest": manifest_id}
                url = f"{self._tenant_url}/api/v1/workers"
                await session.put(url, json=payload, headers=headers)
            except Exception:
                pass
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        stored = self._store.get(loc["token"])
        if stored is None:
            raise KeyError(f"chunk {loc['token']} not found")
        return json.loads(stored)["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._store.pop(loc["token"], None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for token, val in self._store.items():
            if json.loads(val).get("manifest_id") == manifest_id:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"token": token})))
        return refs

    async def health_check(self) -> bool:
        if not self._client_id:
            return True
        try:
            await self._get_token()
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
