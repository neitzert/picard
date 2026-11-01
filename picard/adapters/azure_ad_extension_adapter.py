"""Azure Active Directory / Entra ID extension attribute adapter.

Stores chunks in user directory extension attributes via Microsoft Graph API.
Requires: aiohttp, Azure tenant_id, client_id, client_secret, app_object_id, user_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "azure-ad-extension"
_API_DOCS_URL  = "https://docs.microsoft.com/en-us/graph/api/resources/user"
_API_VERSION   = "v1.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:23423512c3bcae04"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class AzureAdExtensionAdapter(Adapter):

    def __init__(
        self,
        *,
        tenant_id: str = "",
        client_id: str = "",
        client_secret: str = "",
        app_object_id: str = "",
        user_id: str = "",
    ) -> None:
        self._tenant = tenant_id
        self._client_id = client_id
        self._client_secret = client_secret
        self._app_obj_id = app_object_id
        self._user_id = user_id
        self._access_token_cache: str | None = None
        self._reg: dict[str, str] = {}

    async def _get_token(self) -> str:
        import aiohttp
        url = f"https://login.microsoftonline.com/{self._tenant}/oauth2/v2.0/token"
        async with aiohttp.ClientSession() as s:
            async with s.post(url, data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": "https://graph.microsoft.com/.default",
            }) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data["access_token"]

    async def _headers(self) -> dict:
        if not self._access_token_cache:
            self._access_token_cache = await self._get_token()
        return {
            "Authorization": f"Bearer {self._access_token_cache}",
            "Content-Type": "application/json",
        }

    def _ext_name(self, token: str) -> str:
        app_id_clean = self._app_obj_id.replace("-", "") if self._app_obj_id else "picardapp"
        return f"extension_{app_id_clean}_picard_{token}"

    def _ext_manifest(self, token: str) -> str:
        app_id_clean = self._app_obj_id.replace("-", "") if self._app_obj_id else "picardapp"
        return f"extension_{app_id_clean}_picard_manifest_{token}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4096,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "azure-ad-user-extension", "requires": "azure-ad-app"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        hdrs = await self._headers()
        uid = self._user_id
        ext_key = self._ext_name(token)
        mfest_key = self._ext_manifest(token)
        patch = {ext_key: encoded_chunk, mfest_key: manifest_id}
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.patch(
                f"https://graph.microsoft.com/v1.0/users/{uid}",
                json=patch,
            ) as resp:
                resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "user_id": uid, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        hdrs = await self._headers()
        ext_key = self._ext_name(token)
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.get(
                f"https://graph.microsoft.com/v1.0/users/{loc['user_id']}",
                params={"$select": ext_key},
            ) as resp:
                resp.raise_for_status()
                data = await resp.json()
        chunk = data.get(ext_key)
        if not chunk:
            raise KeyError(f"azure-ad-extension chunk not found: {token}")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        self._reg.pop(token, None)
        import aiohttp
        hdrs = await self._headers()
        ext_key = self._ext_name(token)
        mfest_key = self._ext_manifest(token)
        patch = {ext_key: None, mfest_key: None}
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.patch(
                f"https://graph.microsoft.com/v1.0/users/{loc['user_id']}",
                json=patch,
            ) as resp:
                return resp.status in (204, 200, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        if not self._tenant or not self._client_id:
            return False
        try:
            import aiohttp
            hdrs = await self._headers()
            async with aiohttp.ClientSession(headers=hdrs) as s:
                async with s.get("https://graph.microsoft.com/v1.0/organization") as resp:
                    return resp.status in (200, 403)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        self._access_token_cache = None
