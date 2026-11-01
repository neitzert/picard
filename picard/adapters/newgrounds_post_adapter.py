"""Newgrounds.io Cloud Save adapter -- stores chunks as game save data.

Requires: aiohttp, Newgrounds App ID, AES key, user session token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "newgrounds-post"
_BASE          = "https://www.newgrounds.io/v3"
_API_DOCS_URL  = "https://www.newgrounds.io/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8c58ec96ef362b63"
_AUTH_TYPE     = "basic"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NewgroundsPostAdapter(Adapter):
    """Stores chunks via Newgrounds.io Cloud Save API."""

    def __init__(self, *, app_id: str = "", aes_key: str = "",
                 user_session: str = "") -> None:
        self._app_id = app_id
        self._aes_key = aes_key
        self._user_session = user_session
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Basic {self._app_id}:{self._aes_key}",
                "X-Newgrounds-Session-Key": self._user_session,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=4096, persistent=True, ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "newgrounds-app-id,aes-key,user-session",
                  "substrate": "newgrounds-cloud-save"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        save_data = {"chunk": encoded_chunk, "manifest": manifest_id, "token": token}
        async with session.post(
            f"{_BASE}/cloudSave/set",
            json={"id": f"picard_{token}", "data": json.dumps(save_data)},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token,
                                                    "save_id": f"picard_{token}",
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_BASE}/cloudSave/get",
            params={"id": loc["save_id"]},
        ) as resp:
            resp.raise_for_status()
            data_str = (await resp.json()).get("data", "{}")
            data = json.loads(data_str)
            chunk = data.get("chunk", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.post(
                f"{_BASE}/cloudSave/delete",
                json={"id": loc["save_id"]},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/cloudSave/list") as resp:
                if resp.status != 200:
                    return refs
                saves = (await resp.json()).get("saves", [])
            for save in saves:
                save_id = save.get("id", "")
                if not save_id.startswith("picard_"):
                    continue
                data_str = save.get("data", "{}")
                try:
                    data = json.loads(data_str)
                except Exception:
                    continue
                if data.get("manifest") == manifest_id:
                    tok = data.get("token", save_id[len("picard_"):])
                    chunk = data.get("chunk", "")
                    self._reg[tok] = chunk
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok, "save_id": save_id,
                                              "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._app_id or not self._user_session:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/gateway/ping") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
