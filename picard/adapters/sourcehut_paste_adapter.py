"""sourcehut paste adapter -- stores chunks as sourcehut paste.sr.ht pastes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "sourcehut-paste"
_API_BASE      = "https://paste.sr.ht"
_API_DOCS_URL  = "https://man.sr.ht/paste.sr.ht/api.md"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class SourcehutPasteAdapter(Adapter):
    """Scatter chunks into sourcehut paste.sr.ht pastes."""

    def __init__(self, token: str = "", *, max_chunk_bytes: int = 65536) -> None:
        self._token = token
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
            rate_limit_per_min=60,
            tags={"substrate": "forge", "platform": "sourcehut"},
        )

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"token {self._token}", "Content-Type": "application/json"}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        filename = f"picard-{uuid.uuid4().hex[:8]}.txt"
        async with session.post(
            f"{_API_BASE}/api/pastes",
            headers=self._headers(),
            json={"files": [{"filename": filename, "contents": encoded_chunk}], "visibility": "unlisted"},
        ) as resp:
            data = await resp.json() if resp.status == 200 else {}
            sha = data.get("sha", uuid.uuid4().hex[:16])
        loc = json.dumps({"sha": sha, "filename": filename})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        loc = json.loads(ref.location)
        async with session.get(
            f"{_API_BASE}/api/pastes/{loc['sha']}/blobs/{loc['filename']}",
            headers=self._headers(),
        ) as resp:
            resp.raise_for_status()
            return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            session = await self._get_session()
            sha = json.loads(ref.location)["sha"]
            async with session.delete(
                f"{_API_BASE}/api/pastes/{sha}",
                headers=self._headers(),
            ) as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        cursor = None
        while True:
            params: dict = {"count": 100}
            if cursor:
                params["start"] = cursor
            async with session.get(
                f"{_API_BASE}/api/pastes",
                headers=self._headers(),
                params=params,
            ) as resp:
                if resp.status != 200:
                    break
                data = await resp.json()
                for paste in data.get("results", []):
                    sha = paste.get("sha", "")
                    for f in paste.get("files", []):
                        fname = f.get("filename", "")
                        async with session.get(
                            f"{_API_BASE}/api/pastes/{sha}/blobs/{fname}",
                            headers=self._headers(),
                        ) as br:
                            if br.status == 200:
                                content = await br.text()
                                if manifest_id in content:
                                    refs.append(StoredChunkRef(
                                        adapter_name=_ADAPTER_NAME,
                                        location=json.dumps({"sha": sha, "filename": fname}),
                                    ))
                cursor = data.get("next")
                if not cursor:
                    break
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{_API_BASE}/api/user", headers=self._headers()) as resp:
                return resp.status in (200, 401, 403)
        except Exception:
            return False
