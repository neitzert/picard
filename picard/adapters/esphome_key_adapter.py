"""ESPHome global key store adapter -- stores chunks via ESPHome REST API."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "esphome-key"
_API_DOCS_URL  = "https://esphome.io/web-api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class ESPHomeKeyAdapter(Adapter):
    """Scatter chunks into ESPHome device global variable store via REST API."""

    def __init__(
        self,
        host: str = "esphome.local",
        port: int = 6052,
        *,
        password: str = "",
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._host = host
        self._port = port
        self._password = password
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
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
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"substrate": "iot", "platform": "esphome"},
        )

    def _base_url(self) -> str:
        return f"http://{self._host}:{self._port}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        key = f"picard_{uuid.uuid4().hex[:8]}"
        params: dict = {"key": key, "value": encoded_chunk}
        if self._password:
            params["password"] = self._password
        async with session.post(f"{self._base_url()}/global/set", params=params) as resp:
            pass
        loc = json.dumps({"key": key})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        key = json.loads(ref.location)["key"]
        params: dict = {"key": key}
        if self._password:
            params["password"] = self._password
        async with session.get(f"{self._base_url()}/global/get", params=params) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get("value", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            params: dict = {}
            if self._password:
                params["password"] = self._password
            async with session.get(f"{self._base_url()}/", params=params) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
