"""Greenhouse ATS adapter -- stores chunks as candidate activity feed notes.

Requires: aiohttp, Greenhouse API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "greenhouse-note"
_BASE_URL = "https://harvest.greenhouse.io/v1"
_API_DOCS_URL  = "https://developers.greenhouse.io/harvest.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:c99b7762a57449f7"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class GreenhouseNoteAdapter(Adapter):

    def __init__(self, *, api_key: str = "") -> None:
        self._api_key = api_key
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            import base64
            creds = base64.b64encode(f"{self._api_key}:".encode()).decode()
            headers = {"Authorization": f"Basic {creds}", "Content-Type": "application/json"}
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,greenhouse-api-key", "substrate": "greenhouse-candidate-note"},
        )

    async def _get_or_create_candidate(self, token: str) -> int:
        session = await self._get_session()
        payload = {
            "first_name": "Picard",
            "last_name": token,
            "email_addresses": [{"value": f"picard-{token}@picard.invalid", "type": "personal"}],
        }
        async with session.post(f"{_BASE_URL}/candidates", json=payload) as resp:
            resp.raise_for_status()
            return (await resp.json())["id"]

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        candidate_id = await self._get_or_create_candidate(token)
        session = await self._get_session()
        payload = {
            "body": encoded_chunk,
            "user_id": 1,
            "notify_recruiters": False,
            "visibility": "private",
        }
        # greenhouse requires On-Behalf-Of header with a user id
        async with session.post(
            f"{_BASE_URL}/candidates/{candidate_id}/activity_feed",
            json=payload,
            headers={"On-Behalf-Of": "1"},
        ) as resp:
            resp.raise_for_status()
            note_id = (await resp.json())["id"]
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"candidate_id": candidate_id, "note_id": note_id, "token": token, "manifest_id": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.get(f"{_BASE_URL}/candidates/{loc['candidate_id']}/activity_feed") as resp:
            resp.raise_for_status()
            activities = await resp.json()
        for a in activities.get("activities", []):
            if a.get("id") == loc["note_id"]:
                return a.get("body", "")
        raise KeyError(f"note {loc['note_id']} not found")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        session = await self._get_session()
        async with session.delete(
            f"{_BASE_URL}/candidates/{loc['candidate_id']}",
        ) as resp:
            return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE_URL}/users?per_page=1") as resp:
                return resp.status in (200, 403)
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
