"""Pipedrive note adapter -- stores chunks as Pipedrive deal notes.

Each write_chunk creates a deal then attaches a note with the chunk.
list_chunks searches notes by manifest tag in note content.

Requires: aiohttp, Pipedrive API token.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "pipedrive-note"
_API_DOCS_URL  = "https://developers.pipedrive.com/docs/api/v1"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_BASE_URL = "https://api.pipedrive.com/v1"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class PipedriveNoteAdapter(Adapter):

    def __init__(self, *, api_token: str = "") -> None:
        self._api_token = api_token
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def _params(self) -> dict:
        return {"api_token": self._api_token} if self._api_token else {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=80,
            tags={"requires": "aiohttp,pipedrive-api-token", "substrate": "pipedrive-note"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        # Create a deal to attach the note to
        deal_payload = {"title": f"picard-{token}"}
        async with session.post(f"{_BASE_URL}/deals", params=self._params(), json=deal_payload) as resp:
            resp.raise_for_status()
            deal_id = (await resp.json())["data"]["id"]
        # Create note on the deal
        note_payload = {
            "content": f"[picard:{manifest_id}]\n{encoded_chunk}",
            "deal_id": deal_id,
        }
        async with session.post(f"{_BASE_URL}/notes", params=self._params(), json=note_payload) as resp:
            resp.raise_for_status()
            note_id = (await resp.json())["data"]["id"]
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"note_id": note_id, "deal_id": deal_id, "token": token}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.get(f"{_BASE_URL}/notes/{loc['note_id']}", params=self._params()) as resp:
            resp.raise_for_status()
            content = (await resp.json())["data"]["content"]
        # Strip the manifest tag line
        lines = content.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("[picard:"):
                return "\n".join(lines[i + 1:])
        return content

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.delete(f"{_BASE_URL}/notes/{loc['note_id']}", params=self._params()) as resp:
            ok = resp.status in (200, 204, 404)
        # Also delete the stub deal
        await session.delete(f"{_BASE_URL}/deals/{loc['deal_id']}", params=self._params())
        return ok

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        tag = f"[picard:{manifest_id}]"
        params = {**self._params(), "limit": 500}
        async with session.get(f"{_BASE_URL}/notes", params=params) as resp:
            if resp.status != 200:
                return []
            notes = (await resp.json()).get("data") or []
        refs = []
        for note in notes:
            if tag in (note.get("content") or ""):
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"note_id": note["id"], "deal_id": note.get("deal_id"), "token": ""}),
                ))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE_URL}/users/me", params=self._params()) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
