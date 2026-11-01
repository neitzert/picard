"""Joplin note adapter -- stores chunks as Joplin REST API notes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "joplin-note"
_API_BASE = "http://localhost:41184"
_API_DOCS_URL  = "https://joplinapp.org/help/api/references/rest_api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:9b3aa25fd0030774"
_AUTH_TYPE     = "none"


class JoplinNoteAdapter(Adapter):
    """Scatter chunks into Joplin notes via local REST API."""

    def __init__(
        self,
        token: str = "",
        *,
        host: str = "localhost",
        port: int = 41184,
        notebook_id: str = "",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._token = token
        self._base = f"http://{host}:{port}"
        self._notebook_id = notebook_id
        self._max = max_chunk_bytes
        self._session = None

    async def _get_session(self):
        import aiohttp
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=200,
            tags={"substrate": "productivity", "platform": "joplin"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        payload: dict = {"title": f"picard-{uuid.uuid4().hex[:8]}", "body": encoded_chunk}
        if self._notebook_id:
            payload["parent_id"] = self._notebook_id
        async with session.post(
            f"{self._base}/notes",
            params={"token": self._token},
            json=payload,
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            note_id = data.get("id", uuid.uuid4().hex)
        loc = json.dumps({"note_id": note_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        note_id = json.loads(ref.location)["note_id"]
        async with session.get(
            f"{self._base}/notes/{note_id}",
            params={"token": self._token, "fields": "body"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("body", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            session = await self._get_session()
            note_id = json.loads(ref.location)["note_id"]
            async with session.delete(
                f"{self._base}/notes/{note_id}",
                params={"token": self._token},
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with session.get(
                f"{self._base}/notes",
                params={"token": self._token, "fields": "id,body", "page": page, "limit": 100},
            ) as resp:
                if resp.status != 200:
                    break
                data = await resp.json()
                items = data.get("items", data if isinstance(data, list) else [])
                for item in items:
                    if manifest_id in item.get("body", ""):
                        refs.append(StoredChunkRef(
                            adapter_name=_ADAPTER_NAME,
                            location=json.dumps({"note_id": item["id"]}),
                        ))
                if not data.get("has_more", False):
                    break
                page += 1
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/ping") as resp:
                return resp.status == 200
        except Exception:
            return False
