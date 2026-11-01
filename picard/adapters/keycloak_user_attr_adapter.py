"""Keycloak user attribute adapter -- stores chunks in Keycloak user custom attributes.

Requires: aiohttp, Keycloak server, admin credentials, user_id.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "keycloak-user-attr"
_API_DOCS_URL  = "https://www.keycloak.org/docs-api/latest/rest-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:2add7c439c2cf684"
_AUTH_TYPE     = "bearer"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class KeycloakUserAttrAdapter(Adapter):

    def __init__(
        self,
        *,
        server_url: str = "",
        realm: str = "master",
        admin_username: str = "admin",
        admin_password: str = "",
        user_id: str = "",
    ) -> None:
        self._base = server_url.rstrip("/")
        self._realm = realm
        self._admin_user = admin_username
        self._admin_pass = admin_password
        self._user_id = user_id
        self._session = None
        self._token_cache: str | None = None
        self._reg: dict[str, str] = {}

    async def _access_token(self) -> str:
        import aiohttp
        url = f"{self._base}/realms/master/protocol/openid-connect/token"
        async with aiohttp.ClientSession() as s:
            async with s.post(url, data={
                "grant_type": "password",
                "client_id": "admin-cli",
                "username": self._admin_user,
                "password": self._admin_pass,
            }) as resp:
                resp.raise_for_status()
                data = await resp.json()
        return data["access_token"]

    async def _session_headers(self) -> dict:
        if not self._token_cache:
            self._token_cache = await self._access_token()
        return {
            "Authorization": f"Bearer {self._token_cache}",
            "Content-Type": "application/json",
        }

    def _users_url(self) -> str:
        return f"{self._base}/admin/realms/{self._realm}/users"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "keycloak-user-attributes", "requires": "keycloak-admin"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        hdrs = await self._session_headers()
        attr_key = f"picard_{token}"

        if self._user_id:
            uid = self._user_id
            async with aiohttp.ClientSession(headers=hdrs) as s:
                async with s.get(f"{self._users_url()}/{uid}") as resp:
                    resp.raise_for_status()
                    user = await resp.json()
                attrs = user.get("attributes") or {}
                attrs[attr_key] = [encoded_chunk]
                attrs[f"picard_manifest_{token}"] = [manifest_id]
                async with s.put(f"{self._users_url()}/{uid}",
                                 json={"attributes": attrs}) as resp:
                    resp.raise_for_status()
        else:
            async with aiohttp.ClientSession(headers=hdrs) as s:
                payload = {
                    "username": f"picard_{token}",
                    "enabled": False,
                    "attributes": {
                        attr_key: [encoded_chunk],
                        f"picard_manifest_{token}": [manifest_id],
                    },
                }
                async with s.post(self._users_url(), json=payload) as resp:
                    resp.raise_for_status()
                    location = resp.headers.get("Location", "")
                    uid = location.rstrip("/").split("/")[-1]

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
        hdrs = await self._session_headers()
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.get(f"{self._users_url()}/{loc['user_id']}") as resp:
                resp.raise_for_status()
                user = await resp.json()
        attrs = user.get("attributes") or {}
        chunk_list = attrs.get(f"picard_{token}", [])
        if not chunk_list:
            raise KeyError(f"keycloak-user-attr chunk not found: {token}")
        chunk = chunk_list[0]
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        self._reg.pop(token, None)
        if not self._user_id:
            import aiohttp
            hdrs = await self._session_headers()
            async with aiohttp.ClientSession(headers=hdrs) as s:
                async with s.delete(f"{self._users_url()}/{loc['user_id']}") as resp:
                    return resp.status in (204, 404)
        import aiohttp
        hdrs = await self._session_headers()
        async with aiohttp.ClientSession(headers=hdrs) as s:
            async with s.get(f"{self._users_url()}/{loc['user_id']}") as resp:
                resp.raise_for_status()
                user = await resp.json()
            attrs = user.get("attributes") or {}
            attrs.pop(f"picard_{token}", None)
            attrs.pop(f"picard_manifest_{token}", None)
            async with s.put(f"{self._users_url()}/{loc['user_id']}",
                             json={"attributes": attrs}) as resp:
                return resp.status in (204, 200, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._base or not self._admin_pass:
            return []
        import aiohttp
        hdrs = await self._session_headers()
        refs = []
        try:
            async with aiohttp.ClientSession(headers=hdrs) as s:
                async with s.get(f"{self._users_url()}?briefRepresentation=false&max=200") as resp:
                    if resp.status != 200:
                        return []
                    users = await resp.json()
            for user in users:
                attrs = user.get("attributes") or {}
                for key, val_list in attrs.items():
                    if not key.startswith("picard_") or key.startswith("picard_manifest_"):
                        continue
                    token = key.removeprefix("picard_")
                    mfest = (attrs.get(f"picard_manifest_{token}") or [""])[0]
                    if mfest == manifest_id:
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps(
                                {"token": token, "user_id": user["id"], "manifest": manifest_id}
                            ),
                        ))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base:
            return False
        try:
            import aiohttp
            url = f"{self._base}/realms/{self._realm}/.well-known/openid-configuration"
            async with aiohttp.ClientSession() as s:
                async with s.get(url) as resp:
                    return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        self._token_cache = None
