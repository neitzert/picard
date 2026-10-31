"""Misskey note adapter -- stores chunks as Misskey notes (home visibility).

The note text carries "picard:<manifest_id>:<token>" on its first line,
and the encoded chunk on subsequent lines. Queries use the notes/search API.

Requires: aiohttp, Misskey instance URL, API key.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "misskey-note"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class MisskeyNoteAdapter(Adapter):
    """Stores chunks as Misskey notes with home visibility."""

    def __init__(self, *, instance_url: str = "", api_key: str = "") -> None:
        self._base = instance_url.rstrip("/")
        self._api_key = api_key
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"Content-Type": "application/json"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=2048, persistent=True, ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "misskey-instance-url,api-key",
                  "substrate": "misskey-note"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        text = f"picard:{manifest_id}:{token}\n{encoded_chunk}"
        async with session.post(f"{self._base}/api/notes/create",
                                json={"i": self._api_key, "text": text,
                                      "visibility": "home", "localOnly": True}) as resp:
            resp.raise_for_status()
            note_id = (await resp.json())["createdNote"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "note_id": note_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.post(f"{self._base}/api/notes/show",
                                json={"i": self._api_key, "noteId": loc["note_id"]}) as resp:
            resp.raise_for_status()
            text = (await resp.json()).get("text", "")
        lines = text.splitlines()
        chunk = "\n".join(lines[1:]) if len(lines) > 1 else text
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.post(f"{self._base}/api/notes/delete",
                                    json={"i": self._api_key, "noteId": loc["note_id"]}) as resp:
                return resp.status in (204, 200, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            since_id = None
            while True:
                params: dict = {"i": self._api_key, "limit": 100,
                                "query": f"picard:{manifest_id}"}
                if since_id:
                    params["sinceId"] = since_id
                async with session.post(f"{self._base}/api/notes/search",
                                        json=params) as resp:
                    if resp.status != 200:
                        break
                    notes = await resp.json()
                if not notes:
                    break
                for note in notes:
                    nid = note["id"]
                    text = note.get("text", "") or ""
                    first_line = text.splitlines()[0] if text else ""
                    if first_line.startswith(prefix) and nid not in seen:
                        tok = first_line[len(prefix):]
                        seen.add(nid)
                        lines = text.splitlines()
                        chunk = "\n".join(lines[1:]) if len(lines) > 1 else text
                        self._reg[tok] = chunk
                        refs.append(StoredChunkRef(adapter_name=_NAME,
                            location=json.dumps({"token": tok, "note_id": nid,
                                                  "manifest": manifest_id})))
                since_id = notes[-1]["id"]
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            if _extract_manifest(chunk) == manifest_id and tok not in seen:
                seen.add(tok)
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "note_id": "",
                                          "manifest": manifest_id})))
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.post(f"{self._base}/api/i", json={"i": self._api_key}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
