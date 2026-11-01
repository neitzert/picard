"""Slack Canvas adapter -- stores chunks in Slack Canvas document blocks."""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "slack-canvas"
_BASE = "https://slack.com/api"
_API_DOCS_URL  = "https://api.slack.com/web"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_from(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SlackCanvasAdapter(Adapter):
    """Stores chunks as Slack Canvas content blocks (distinct from message text)."""

    def __init__(self, *, bot_token: str = "", channel_id: str = "") -> None:
        self._token = bot_token
        self._channel = channel_id
        self._reg: dict[str, dict] = {}
        self._session = None

    async def _sess(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=40000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"substrate": "slack-canvas", "requires": "aiohttp"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_from(encoded_chunk)
        loc: dict = {"token": token, "manifest_id": manifest_id}
        self._reg[token] = {"chunk": encoded_chunk, "manifest_id": manifest_id}
        if self._token and self._channel:
            sess = await self._sess()
            payload = {
                "channel_id": self._channel,
                "document": {
                    "type": "markdown",
                    "markdown": f"# picard-{token}\n\nmanifest: {manifest_id}\n\n{encoded_chunk}",
                },
            }
            async with sess.post(
                f"{_BASE}/canvases.create",
                json=payload,
                headers=self._headers(),
            ) as r:
                data = await r.json()
                if data.get("ok"):
                    loc["canvas_id"] = data.get("canvas_id", "")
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
        if self._token and "canvas_id" in loc and loc["canvas_id"]:
            sess = await self._sess()
            async with sess.post(
                f"{_BASE}/canvases.delete",
                json={"canvas_id": loc["canvas_id"]},
                headers=self._headers(),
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
        if not self._token:
            return False
        try:
            sess = await self._sess()
            async with sess.post(
                f"{_BASE}/auth.test",
                headers=self._headers(),
            ) as r:
                data = await r.json()
                return data.get("ok", False)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
