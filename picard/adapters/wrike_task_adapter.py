"""Wrike task adapter -- stores chunks as Wrike task descriptions.

Requires: aiohttp, a Wrike API token, a folder ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "wrike-task"
_BASE          = "https://www.wrike.com/api/v4"
_API_DOCS_URL  = "https://developers.wrike.com/api/v4/"
_API_VERSION   = "v4"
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


class WrikeTaskAdapter(Adapter):

    def __init__(self, *, api_token: str = "", folder_id: str = "") -> None:
        self._api_token = api_token
        self._folder_id = folder_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,wrike-api-token", "substrate": "wrike-task-description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/folders/{self._folder_id}/tasks",
            json={"title": f"picard:{manifest_id}:{token}", "description": encoded_chunk},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        task_id = data["data"][0]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "task_id": task_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_BASE}/tasks/{loc['task_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["data"][0]["description"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{_BASE}/tasks/{loc['task_id']}") as resp:
            resp.raise_for_status()
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            next_page = None
            while True:
                params: dict = {"title": f"picard:{manifest_id}"}
                if next_page:
                    params["nextPageToken"] = next_page
                async with session.get(
                    f"{_BASE}/folders/{self._folder_id}/tasks", params=params,
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for task in data.get("data", []):
                    title = task.get("title", "")
                    if title.startswith(prefix):
                        tok = title[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "task_id": task["id"],
                                                      "manifest": manifest_id}),
                            ))
                next_page = data.get("nextPageToken")
                if not next_page:
                    break
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "task_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/contacts", params={"me": "true"}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
