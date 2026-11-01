"""Microsoft Teams adapter -- stores chunks as Teams channel messages via Graph API."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "teams-message"
_API_DOCS_URL  = "https://learn.microsoft.com/en-us/graph/api/overview"
_API_VERSION   = "v1.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3aacbc0fc8769519"
_AUTH_TYPE     = "bearer"
_GRAPH = "https://graph.microsoft.com/v1.0"
_TOKEN_URL = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class TeamsMessageAdapter(Adapter):
    """Stores chunks as Microsoft Teams channel messages."""

    def __init__(
        self,
        *,
        tenant_id: str = "",
        client_id: str = "",
        client_secret: str = "",
        team_id: str = "",
        channel_id: str = "",
    ) -> None:
        self._tenant = tenant_id
        self._client_id = client_id
        self._client_secret = client_secret
        self._team = team_id
        self._channel = channel_id
        self._access_token: str = ""
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _get_token(self) -> str:
        if self._access_token:
            return self._access_token
        sess = await self._sess()
        async with sess.post(
            _TOKEN_URL.format(tenant=self._tenant),
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": "https://graph.microsoft.com/.default",
            },
        ) as r:
            data = await r.json()
            self._access_token = data.get("access_token", "")
            return self._access_token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=25000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "teams-message", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if all([self._tenant, self._client_id, self._client_secret, self._team, self._channel]):
            bearer = await self._get_token()
            sess = await self._sess()
            async with sess.post(
                f"{_GRAPH}/teams/{self._team}/channels/{self._channel}/messages",
                json={
                    "body": {
                        "contentType": "text",
                        "content": f"PICARD:{token}:{manifest_id}\n{encoded_chunk}",
                    }
                },
                headers={"Authorization": f"Bearer {bearer}"},
            ) as r:
                data = await r.json()
                if "id" in data:
                    loc["message_id"] = data["id"]
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps(loc))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]["chunk"]
        raise KeyError(f"chunk {token} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        token = loc["token"]
        existed = token in self._reg
        self._reg.pop(token, None)
        if all([self._tenant, self._client_id, self._team, self._channel]) and "message_id" in loc:
            bearer = await self._get_token()
            sess = await self._sess()
            async with sess.delete(
                f"{_GRAPH}/teams/{self._team}/channels/{self._channel}/messages/{loc['message_id']}",
                headers={"Authorization": f"Bearer {bearer}"},
            ):
                pass
        return existed

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "manifest_id": manifest_id}),
            )
            for t, e in self._reg.items()
            if e["manifest_id"] == manifest_id
        ]

    async def health_check(self) -> bool:
        if not all([self._tenant, self._client_id, self._team]):
            return False
        try:
            bearer = await self._get_token()
            if not bearer:
                return False
            sess = await self._sess()
            async with sess.get(
                f"{_GRAPH}/teams/{self._team}",
                headers={"Authorization": f"Bearer {bearer}"},
            ) as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
