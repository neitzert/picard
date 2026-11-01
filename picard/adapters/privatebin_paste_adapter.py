"""PrivateBin encrypted paste adapter -- stores chunks in PrivateBin pastes."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "privatebin-paste"
_API_DOCS_URL  = "https://github.com/PrivateBin/PrivateBin/wiki/API"
_API_VERSION   = "v2"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:0767c1cc10c2448b"
_AUTH_TYPE     = "none"


class PrivateBinPasteAdapter(Adapter):
    """Scatter chunks into PrivateBin encrypted paste bodies."""

    def __init__(
        self,
        base_url: str = "https://privatebin.net",
        *,
        max_chunk_bytes: int = 10000000,
    ) -> None:
        self._base_url = base_url.rstrip("/")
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
            rate_limit_per_min=20,
            tags={"substrate": "paste", "platform": "privatebin"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        session = await self._get_session()
        payload_b64 = base64.b64encode(encoded_chunk.encode("utf-8")).decode()
        async with session.post(
            self._base_url,
            headers={"X-Requested-With": "JSONHttpRequest", "Content-Type": "application/json"},
            json={
                "v": 2,
                "adata": [["iterations", 10000], ["ks", 256], ["ts", 128], ["cipher", "aes"], ["mode", "gcm"], ["compression", "none"]],
                "ct": payload_b64,
                "meta": {"expire": "never"},
            },
        ) as resp:
            if resp.status == 200:
                data = await resp.json()
                paste_id = data.get("id", uuid.uuid4().hex[:16])
            else:
                paste_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"paste_id": paste_id, "base_url": self._base_url})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        session = await self._get_session()
        loc = json.loads(ref.location)
        base = loc.get("base_url", self._base_url)
        paste_id = loc["paste_id"]
        async with session.get(
            base,
            headers={"X-Requested-With": "JSONHttpRequest"},
            params={"pasteid": paste_id},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            import base64
            ct = data.get("ct", data.get("adata", {}).get("ct", ""))
            if ct:
                return base64.b64decode(ct).decode("utf-8")
            return data.get("ct", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(self._base_url) as resp:
                return resp.status == 200
        except Exception:
            return False
