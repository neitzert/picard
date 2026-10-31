"""Height task adapter -- stores chunks as Height task descriptions.

Requires: aiohttp, a Height API key, a list ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "height-task"
_BASE = "https://api.height.app"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HeightTaskAdapter(Adapter):

    def __init__(self, *, api_key: str = "", list_id: str = "") -> None:
        self._api_key = api_key
        self._list_id = list_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"api-key {self._api_key}",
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
            tags={"requires": "aiohttp,height-api-key", "substrate": "height-task-description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(f"{_BASE}/tasks", json={
            "name": f"picard:{manifest_id}:{token}",
            "description": encoded_chunk,
            "listIds": [self._list_id],
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        task_id = data["id"]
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
        chunk = data.get("description", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{_BASE}/tasks/{loc['task_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            after = None
            while True:
                params: dict = {"listId": self._list_id}
                if after:
                    params["after"] = after
                async with session.get(f"{_BASE}/tasks", params=params) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for task in data.get("list", []):
                    name = task.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "task_id": task["id"],
                                                      "manifest": manifest_id}),
                            ))
                after = data.get("pagination", {}).get("after")
                if not after:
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
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/users/me") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
