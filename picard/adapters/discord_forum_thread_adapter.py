"""Discord forum thread adapter -- stores chunks as forum thread starter messages.

Each chunk is the opening message of a new forum thread. The thread name
carries "picard:<manifest_id>:<token>" for listing. Requires a bot token
with SEND_MESSAGES + CREATE_PUBLIC_THREADS in the forum channel.

Requires: aiohttp, Discord bot token, forum channel ID.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "discord-forum-thread"
_API           = "https://discord.com/api/v10"
_API_DOCS_URL  = "https://discord.com/developers/docs/reference"
_API_VERSION   = "10"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class DiscordForumThreadAdapter(Adapter):
    """Stores chunks as Discord forum thread starter messages."""

    def __init__(self, *, bot_token: str = "", channel_id: str = "") -> None:
        self._token = bot_token
        self._channel_id = channel_id
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Authorization": f"Bot {self._token}",
                         "Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=1800, persistent=True, ordered=False,
            rate_limit_per_min=5,
            tags={"requires": "discord-bot-token,forum-channel-id",
                  "substrate": "discord-forum-thread"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        async with session.post(f"{_API}/channels/{self._channel_id}/threads",
                                json={"name": f"picard:{manifest_id}:{token}",
                                      "message": {"content": encoded_chunk},
                                      "auto_archive_duration": 10080}) as resp:
            resp.raise_for_status()
            thread_id = (await resp.json())["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "thread_id": thread_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_API}/channels/{loc['thread_id']}/messages",
                               params={"limit": "1"}) as resp:
            resp.raise_for_status()
            messages = await resp.json()
        chunk = messages[0]["content"] if messages else ""
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{_API}/channels/{loc['thread_id']}") as resp:
                return resp.status in (200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        session = await self._get_session()
        for suffix in ("threads/archived/public", "threads/archived/private"):
            try:
                before = None
                while True:
                    params: dict = {"limit": "100"}
                    if before:
                        params["before"] = before
                    async with session.get(
                            f"{_API}/channels/{self._channel_id}/{suffix}",
                            params=params) as resp:
                        if resp.status != 200:
                            break
                        data = await resp.json()
                    threads = data.get("threads", [])
                    if not threads:
                        break
                    for t in threads:
                        name = t.get("name", "")
                        tid = t["id"]
                        if name.startswith(prefix) and tid not in seen:
                            tok = name[len(prefix):]
                            seen.add(tid)
                            refs.append(StoredChunkRef(adapter_name=_NAME,
                                location=json.dumps({"token": tok, "thread_id": tid,
                                                      "manifest": manifest_id})))
                    if not data.get("has_more"):
                        break
                    before = threads[-1]["thread_metadata"]["archive_timestamp"]
            except Exception:
                pass
        try:
            async with session.get(
                    f"{_API}/channels/{self._channel_id}/threads/active") as resp:
                if resp.status == 200:
                    for t in (await resp.json()).get("threads", []):
                        name = t.get("name", "")
                        tid = t["id"]
                        if name.startswith(prefix) and tid not in seen:
                            tok = name[len(prefix):]
                            seen.add(tid)
                            refs.append(StoredChunkRef(adapter_name=_NAME,
                                location=json.dumps({"token": tok, "thread_id": tid,
                                                      "manifest": manifest_id})))
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "thread_id": "",
                                          "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._token or not self._channel_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/channels/{self._channel_id}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
