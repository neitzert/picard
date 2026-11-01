"""Scratch project adapter -- stores chunks in Scratch project notes.

Requires: aiohttp, Scratch session_token, username, project_id.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "scratch-project"
_BASE = "https://api.scratch.mit.edu"
_API_DOCS_URL  = "https://api.scratch.mit.edu/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"
_PROXY = "https://scratch.mit.edu"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ScratchProjectAdapter(Adapter):
    """Stores chunks in Scratch project notes fields."""

    def __init__(self, *, session_token: str = "", username: str = "",
                 project_id: str = "") -> None:
        self._session_token = session_token
        self._username = username
        self._project_id = project_id
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "x-token": self._session_token,
                "x-requested-with": "XMLHttpRequest",
                "Cookie": f"scratchsessionsid={self._session_token}",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=5000, persistent=True, ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "scratch-session-token,username,project-id",
                  "substrate": "scratch-project-notes"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        session = await self._get_session()
        notes = f"picard:{manifest_id}:{token}\n{encoded_chunk}"
        async with session.put(
            f"{_PROXY}/proxy/projects/{self._project_id}",
            json={"notes": notes},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token,
                                                    "project_id": self._project_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_BASE}/projects/{loc['project_id']}/") as resp:
            resp.raise_for_status()
            notes = (await resp.json()).get("notes", "")
        lines = notes.splitlines()
        chunk = lines[-1] if len(lines) >= 2 else notes
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.put(
                f"{_PROXY}/proxy/projects/{loc['project_id']}",
                json={"notes": ""},
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            session = await self._get_session()
            async with session.get(
                f"{_BASE}/users/{self._username}/projects/",
                params={"limit": 40},
            ) as resp:
                if resp.status != 200:
                    return refs
                projects = await resp.json()
            for proj in projects:
                notes = proj.get("notes", "")
                if f"picard:{manifest_id}:" in notes:
                    lines = notes.splitlines()
                    if lines:
                        header_parts = lines[0].split(":", 2)
                        tok = header_parts[2] if len(header_parts) == 3 else ""
                        chunk = "\n".join(lines[1:])
                        if tok:
                            self._reg[tok] = chunk
                            refs.append(StoredChunkRef(adapter_name=_NAME,
                                location=json.dumps({"token": tok,
                                                      "project_id": str(proj.get("id", "")),
                                                      "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._session_token or not self._username:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/users/{self._username}/") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
