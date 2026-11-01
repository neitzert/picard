"""Label Studio annotation adapter -- stores chunks as Label Studio tasks.

Label Studio is an open-source data labeling platform, commonly self-hosted.
Requires: aiohttp, an API token, base URL, project ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "label-studio-annotation"
_API_DOCS_URL  = "https://labelstud.io/api/"
_API_VERSION   = "v1"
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


class LabelStudioAnnotationAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        base_url: str = "http://localhost:8080",
        project_id: int = 0,
    ) -> None:
        self._api_token = api_token
        self._base_url = base_url.rstrip("/")
        self._project_id = project_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Token {self._api_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=524288,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,label-studio-token", "substrate": "label-studio-task",
                  "self-hostable": "true"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{self._base_url}/api/tasks",
            json={"data": {"picard_name": f"picard:{manifest_id}:{token}",
                           "picard_data": encoded_chunk},
                  "project": self._project_id},
        ) as resp:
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
        async with session.get(f"{self._base_url}/api/tasks/{loc['task_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("data", {}).get("picard_data", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._base_url}/api/tasks/{loc['task_id']}") as resp:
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
                    f"{self._base_url}/api/tasks",
                    params={"project": str(self._project_id), "page_size": "100", "page": str(page)},
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                tasks = data.get("tasks", data) if isinstance(data, dict) else data
                if not tasks:
                    break
                for task in tasks if isinstance(tasks, list) else []:
                    pname = task.get("data", {}).get("picard_name", "")
                    if pname.startswith(prefix):
                        tok = pname[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "task_id": task["id"],
                                                      "manifest": manifest_id}),
                            ))
                total = data.get("total", 0) if isinstance(data, dict) else 0
                if page * 100 >= total:
                    break
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "task_id": 0, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token or not self._base_url:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/api/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
