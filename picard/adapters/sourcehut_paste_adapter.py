"""sourcehut-paste adapter -- stores chunks as pastes on paste.sr.ht.

Requires: aiohttp
Credentials: SOURCEHUT_TOKEN
"""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "sourcehut-paste"
_BASE = "https://paste.sr.ht/api"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SourcehutPasteAdapter(Adapter):
    """Store chunks as pastes on paste.sr.ht."""

    def __init__(self, *, token: str = "") -> None:
        self._token = token or os.getenv("SOURCEHUT_TOKEN", "")

    def _headers(self) -> dict:
        return {"Authorization": f"token {self._token}", "Content-Type": "application/json"}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512 * 1024,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "sourcehut-paste", "type": "devtool"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp

        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        filename = (
            f"picard_{manifest_id}_{uuid.uuid4().hex}.txt"
            if manifest_id
            else f"picard_{uuid.uuid4().hex}.txt"
        )
        body = {
            "files": [{"filename": filename, "contents": encoded_chunk}],
            "visibility": "private",
        }
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{_BASE}/pastes", json=body, headers=self._headers()) as resp:
                resp.raise_for_status()
                data = await resp.json()
        paste_id = data["sha"]
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"paste_id": paste_id, "filename": filename}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp

        loc = json.loads(ref.location)
        paste_id = loc["paste_id"]
        filename = loc["filename"]
        url = f"{_BASE}/pastes/{paste_id}/blobs/{filename}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=self._headers()) as resp:
                resp.raise_for_status()
                return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp

        paste_id = json.loads(ref.location)["paste_id"]
        url = f"{_BASE}/pastes/{paste_id}"
        async with aiohttp.ClientSession() as session:
            async with session.delete(url, headers=self._headers()) as resp:
                return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp

        refs = []
        prefix = f"picard_{manifest_id}_"
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{_BASE}/pastes", headers=self._headers()) as resp:
                if resp.status != 200:
                    return refs
                data = await resp.json()
        for paste in data.get("results", []):
            for f in paste.get("files", []):
                if f.get("filename", "").startswith(prefix):
                    refs.append(
                        StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"paste_id": paste["sha"], "filename": f["filename"]}),
                        )
                    )
        return refs

    async def health_check(self) -> bool:
        try:
            import aiohttp

            async with aiohttp.ClientSession() as session:
                async with session.get(f"{_BASE}/me", headers=self._headers()) as resp:
                    return resp.status == 200
        except Exception:
            return False
