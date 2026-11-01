"""Teamwork task adapter -- stores chunks as Teamwork task descriptions.

Requires: aiohttp, a Teamwork API key, site subdomain, tasklist ID.
"""
from __future__ import annotations

import base64
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "teamwork-task"
_API_DOCS_URL  = "https://apidocs.teamwork.com/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:fc49889a5c58e925"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class TeamworkTaskAdapter(Adapter):

    def __init__(self, *, api_key: str = "", site: str = "", tasklist_id: str = "") -> None:
        self._api_key = api_key
        self._site = site
        self._tasklist_id = tasklist_id
        self._reg: dict[str, str] = {}
        self._session = None

    def _base(self) -> str:
        return f"https://{self._site}.teamwork.com/projects/api/v3"

    def _auth_header(self) -> str:
        creds = base64.b64encode(f"{self._api_key}:x".encode()).decode()
        return f"Basic {creds}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._auth_header(),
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
            tags={"requires": "aiohttp,teamwork-api-key", "substrate": "teamwork-task-description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{self._base()}/tasklists/{self._tasklist_id}/tasks.json",
            json={"todo-item": {"name": f"picard:{manifest_id}:{token}", "description": encoded_chunk}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        task_id = str(data["todo-item"]["id"])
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
        async with session.get(f"{self._base()}/tasks/{loc['task_id']}.json") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["todo-item"]["description"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._base()}/tasks/{loc['task_id']}.json") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    f"{self._base()}/tasklists/{self._tasklist_id}/tasks.json",
                    params={"searchTerm": f"picard:{manifest_id}", "page": page},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                tasks = data.get("todo-items", [])
                if not tasks:
                    break
                for task in tasks:
                    name = task.get("name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "task_id": str(task["id"]),
                                                      "manifest": manifest_id}),
                            ))
                page += 1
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
        if not self._api_key or not self._site:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base()}/me.json") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
