"""Figma comment adapter -- stores chunks as Figma file comments.

Due to Figma's 2000-character comment limit, max_chunk_bytes is capped at 1800
to leave room for the metadata prefix.

Requires: aiohttp, a Figma API token, file key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "figma-comment"
_API           = "https://api.figma.com/v1"
_API_DOCS_URL  = "https://www.figma.com/developers/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e52adfcdea8965c0"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class FigmaCommentAdapter(Adapter):

    def __init__(self, *, api_token: str = "", file_key: str = "") -> None:
        self._api_token = api_token
        self._file_key = file_key
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "X-Figma-Token": self._api_token,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=1800,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,figma-api-token", "substrate": "figma-file-comment"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        message = f"picard:{manifest_id}:{token} {encoded_chunk}"
        async with session.post(
            f"{_API}/files/{self._file_key}/comments",
            json={"message": message},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        comment_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "comment_id": comment_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_API}/files/{self._file_key}/comments") as resp:
            resp.raise_for_status()
            data = await resp.json()
        target_id = loc["comment_id"]
        for comment in data.get("comments", []):
            if comment.get("id") == target_id:
                msg = comment.get("message", "")
                sep = msg.find(" ")
                chunk = msg[sep + 1:] if sep >= 0 else msg
                self._reg[loc["token"]] = chunk
                return chunk
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{_API}/files/{self._file_key}/comments/{loc['comment_id']}",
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
                params: dict = {}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(
                    f"{_API}/files/{self._file_key}/comments", params=params,
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for comment in data.get("comments", []):
                    msg = comment.get("message", "")
                    if msg.startswith(search):
                        header = msg.split(" ")[0]
                        parts = header.split(":")
                        if len(parts) >= 4:
                            tok = parts[3]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "comment_id": comment["id"],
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
                    location=json.dumps({"token": token, "comment_id": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/me") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
