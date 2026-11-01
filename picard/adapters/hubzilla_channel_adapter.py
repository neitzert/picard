"""Hubzilla channel adapter -- stores chunks as Hubzilla channel posts.

Requires: aiohttp, Hubzilla API URL, channel_nick, api_token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hubzilla-channel"
_API_DOCS_URL  = "https://framagit.org/hubzilla/core/-/wikis/home"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:b34b52b26cdcd326"
_AUTH_TYPE     = "api-key"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HubzillaChannelAdapter(Adapter):
    """Stores chunks as Hubzilla channel posts via Zot/API."""

    def __init__(self, *, api_url: str = "", channel_nick: str = "",
                 api_token: str = "") -> None:
        self._base = api_url.rstrip("/")
        self._channel_nick = channel_nick
        self._api_token = api_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bearer {self._api_token}",
                         "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=4096, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "hubzilla-api-url,channel-nick,api-token",
                  "substrate": "hubzilla-channel"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        async with session.post(
            f"{self._base}/api/z/1.0/item/update",
            json={"body": encoded_chunk,
                  "channel": self._channel_nick,
                  "tags": [f"#picard_{manifest_id}_{token}"],
                  "item_private": 1},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            item_id = data.get("item", {}).get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "item_id": item_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/z/1.0/item/full/{loc['item_id']}",
        ) as resp:
            resp.raise_for_status()
            chunk = (await resp.json()).get("body", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/z/1.0/item/delete/{loc['item_id']}",
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/z/1.0/channel/stream",
                params={"channel": self._channel_nick, "limit": 50,
                        "tags": f"picard_{manifest_id}"},
            ) as resp:
                if resp.status != 200:
                    return refs
                items = (await resp.json()).get("items", [])
            for item in items:
                body = item.get("body", "")
                if not body:
                    continue
                item_id = item.get("id", "")
                tok = uuid.uuid4().hex[:16]
                self._reg[tok] = body
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "item_id": item_id,
                                          "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/z/1.0/ping") as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
