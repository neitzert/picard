"""arXiv submission adapter -- stores chunks in abstract via SWORD/AtomPub."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "arxiv-submission"
_SWORD_BASE = "https://arxiv.org/sword-app"
_API_DOCS_URL  = "https://info.arxiv.org/help/api/index.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ArxivSubmissionAdapter(Adapter):
    """Stores chunks in arXiv submission abstract via SWORD AtomPub protocol."""

    def __init__(self, *, username: str = "", password: str = "",
                 base_url: str = _SWORD_BASE) -> None:
        self._username = username or os.getenv("ARXIV_USERNAME", "")
        self._password = password or os.getenv("ARXIV_PASSWORD", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

    def _auth(self):
        import aiohttp
        return aiohttp.BasicAuth(self._username, self._password)

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(auth=self._auth())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"requires": "aiohttp", "substrate": "arxiv"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        atom_entry = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<entry xmlns="http://www.w3.org/2005/Atom"'
            '       xmlns:arxiv="http://arxiv.org/schemas/atom">'
            f'<title>picard:{token}</title>'
            f'<summary>{encoded_chunk}</summary>'
            '</entry>'
        )
        headers = {"Content-Type": "application/atom+xml"}
        async with session.post(f"{self._base_url}/col/hep-th",
                                data=atom_entry,
                                headers=headers) as resp:
            resp.raise_for_status()
            text = await resp.text()
        submission_id = token
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token,
                                 "submission_id": submission_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        async with session.get(
                f"{self._base_url}/edit/{loc['submission_id']}") as resp:
            resp.raise_for_status()
            text = await resp.text()
        import re
        m = re.search(r"<summary[^>]*>(.*?)</summary>", text, re.DOTALL)
        chunk = m.group(1).strip() if m else ""
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{self._base_url}/edit/{loc['submission_id']}") as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        if not (self._username and self._password):
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/servicedocument") as resp:
                return resp.status in (200, 401)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
