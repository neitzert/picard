"""Miro sticky note adapter -- stores chunks as sticky notes on a Miro board.

Requires: aiohttp, a Miro OAuth token, board ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "miro-sticky-note"
_API           = "https://api.miro.com/v2"
_API_DOCS_URL  = "https://developers.miro.com/reference/api-reference"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class MiroStickyNoteAdapter(Adapter):

    def __init__(self, *, oauth_token: str = "", board_id: str = "") -> None:
        self._oauth_token = oauth_token
        self._board_id = board_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._oauth_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=6000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,miro-oauth-token", "substrate": "miro-sticky-note"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        header = f"picard:{manifest_id}:{token}"
        async with session.post(
            f"{_API}/boards/{self._board_id}/sticky_notes",
            json={"data": {"content": f"{header}\n{encoded_chunk}"}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        item_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "item_id": item_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_API}/boards/{self._board_id}/sticky_notes/{loc['item_id']}",
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        content = data.get("data", {}).get("content", "")
        lines = content.splitlines()
        chunk = "\n".join(lines[1:]) if lines and lines[0].startswith("picard:") else content
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{_API}/boards/{self._board_id}/items/{loc['item_id']}",
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        search = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            cursor = None
            while True:
                params: dict = {"type": "sticky_note", "limit": "50"}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(
                    f"{_API}/boards/{self._board_id}/items", params=params,
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for item in data.get("data", []):
                    content = item.get("data", {}).get("content", "")
                    if content.startswith(search):
                        first_line = content.splitlines()[0]
                        parts = first_line.split(":")
                        if len(parts) >= 4:
                            tok = parts[3]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "item_id": item["id"],
                                                          "manifest": manifest_id}),
                                ))
                cursor = data.get("cursor")
                if not cursor:
                    break
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "item_id": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._oauth_token or not self._board_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/boards/{self._board_id}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
