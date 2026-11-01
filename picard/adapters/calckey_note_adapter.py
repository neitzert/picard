"""Calckey/Firefish note adapter -- stores chunks as notes.

Calckey (now Firefish) is a Misskey fork; uses the same /api/notes/create API.
Requires: aiohttp, instance URL, api_token.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "calckey-note"
_API_DOCS_URL  = "https://misskey-hub.net/docs/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CalckeyNoteAdapter(Adapter):
    """Stores chunks as Calckey/Firefish notes."""

    def __init__(self, *, instance_url: str = "", api_token: str = "") -> None:
        self._base = instance_url.rstrip("/")
        self._api_token = api_token
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=3000, persistent=True, ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "calckey-url,api-token",
                  "substrate": "calckey-note"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        text = f"$[picard {manifest_id} {token}]\n{encoded_chunk}"
        async with session.post(
            f"{self._base}/api/notes/create",
            json={"i": self._api_token, "text": text,
                  "visibility": "followers"},
        ) as resp:
            resp.raise_for_status()
            note_id = (await resp.json()).get("createdNote", {}).get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "note_id": note_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.post(
            f"{self._base}/api/notes/show",
            json={"i": self._api_token, "noteId": loc["note_id"]},
        ) as resp:
            resp.raise_for_status()
            text = (await resp.json()).get("text", "")
        lines = text.splitlines()
        chunk = lines[-1] if len(lines) >= 2 else text
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.post(
                f"{self._base}/api/notes/delete",
                json={"i": self._api_token, "noteId": loc["note_id"]},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.post(
                f"{self._base}/api/notes/search",
                json={"i": self._api_token, "query": f"$[picard {manifest_id}",
                      "limit": 50},
            ) as resp:
                if resp.status != 200:
                    return refs
                notes = await resp.json()
            prefix = f"$[picard {manifest_id} "
            for note in notes:
                text = note.get("text", "")
                if not text.startswith(prefix):
                    continue
                header_end = text.index("]\n") if "]\n" in text else -1
                if header_end == -1:
                    continue
                header = text[len(prefix):header_end]
                tok = header.strip()
                chunk = text[header_end + 2:]
                self._reg[tok] = chunk
                refs.append(StoredChunkRef(adapter_name=_NAME,
                    location=json.dumps({"token": tok, "note_id": note.get("id", ""),
                                          "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base or not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.post(f"{self._base}/api/meta", json={}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
