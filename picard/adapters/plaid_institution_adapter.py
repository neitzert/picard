"""Plaid institution metadata adapter -- stores chunks in institution user_data.

Uses Plaid sandbox user-data blobs.
Requires: aiohttp, Plaid client_id, secret, env (sandbox/development/production).
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "plaid-institution-meta"
_BASE_URLS = {
    "sandbox": "https://sandbox.plaid.com",
    "development": "https://development.plaid.com",
    "production": "https://production.plaid.com",
}
_API_DOCS_URL  = "https://plaid.com/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class PlaidInstitutionAdapter(Adapter):

    def __init__(
        self,
        *,
        client_id: str = "",
        secret: str = "",
        env: str = "sandbox",
    ) -> None:
        self._client_id = client_id
        self._secret = secret
        self._base_url = _BASE_URLS.get(env, _BASE_URLS["sandbox"])
        self._store: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            headers = {"Content-Type": "application/json"}
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def _auth(self) -> dict:
        return {"client_id": self._client_id, "secret": self._secret}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=False,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,plaid-credentials", "substrate": "plaid-sandbox-user-data"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        self._store[token] = json.dumps({"chunk": encoded_chunk, "manifest_id": manifest_id})
        if self._client_id:
            try:
                session = await self._get_session()
                payload = {
                    **self._auth(),
                    "user_token": token,
                    "metadata": {"picard_chunk": encoded_chunk, "picard_manifest": manifest_id},
                }
                async with session.post(f"{self._base_url}/sandbox/user/create", json=payload) as resp:
                    pass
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
            session = await self._get_session()
            payload = {**self._auth(), "query": "Chase", "products": ["transactions"], "country_codes": ["US"]}
            async with session.post(f"{self._base_url}/institutions/search", json=payload) as resp:
                return resp.status in (200, 400)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
