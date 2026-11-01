"""Recurly account note adapter -- stores chunks in account notes."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "recurly-account-note"
_API_BASE      = "https://v3.recurly.com"
_API_DOCS_URL  = "https://developers.recurly.com/api/v2021-02-25"
_API_VERSION   = "2021-02-25"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:31babc46a6febf84"
_AUTH_TYPE     = "basic"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class RecurlyAccountNoteAdapter(Adapter):
    """Stores chunks in Recurly account notes via the Recurly v3 API."""

    def __init__(self, *, api_key: str = "", base_url: str = _API_BASE) -> None:
        self._api_key = api_key or os.getenv("RECURLY_API_KEY", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h = {"Accept": "application/vnd.recurly+json; version=2021-02-25",
             "Content-Type": "application/json"}
        if self._api_key:
            import base64
            creds = base64.b64encode(f"{self._api_key}:".encode()).decode()
            h["Authorization"] = f"Basic {creds}"
        return h

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp", "substrate": "recurly"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        account_code = f"picard-{token}"
        session = await self._get_session()
        account_payload = {
            "code": account_code,
            "email": f"picard-{token}@example.com",
        }
        async with session.post(f"{self._base_url}/accounts",
                                json=account_payload) as resp:
            resp.raise_for_status()
            acct_data = await resp.json()
        note_payload = {
            "message": encoded_chunk,
        }
        async with session.post(
                f"{self._base_url}/accounts/{account_code}/notes",
                json=note_payload) as resp:
            resp.raise_for_status()
            note_data = await resp.json()
        note_id = str(note_data.get("id", token))
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "account_code": account_code,
                                 "note_id": note_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        async with session.get(
                f"{self._base_url}/accounts/{loc['account_code']}/notes") as resp:
            resp.raise_for_status()
            body = await resp.json()
        chunk = ""
        for note in body.get("data", []):
            if str(note.get("id")) == loc["note_id"]:
                chunk = note.get("message", "")
                break
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{self._base_url}/accounts/{loc['account_code']}") as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        url = f"{self._base_url}/accounts"
        params = {"limit": 200}
        while url:
            async with session.get(url, params=params) as resp:
                resp.raise_for_status()
                body = await resp.json()
            for acct in body.get("data", []):
                code = acct.get("code", "")
                if not code.startswith("picard-"):
                    continue
                token = code[len("picard-"):]
                async with session.get(
                        f"{self._base_url}/accounts/{code}/notes") as resp2:
                    if resp2.status != 200:
                        continue
                    note_body = await resp2.json()
                for note in note_body.get("data", []):
                    chunk = note.get("message", "")
                    if _manifest_id_from_chunk(chunk) == manifest_id:
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps(
                                {"token": token,
                                 "account_code": code,
                                 "note_id": str(note.get("id", "")),
                                 "manifest": manifest_id}),
                        ))
            next_cursor = body.get("next")
            if next_cursor:
                url = f"{self._base_url}/accounts"
                params = {"limit": 200, "cursor": next_cursor}
            else:
                url = None
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/sites") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
