"""Tasmota device rule adapter -- stores chunks as Tasmota device rule strings."""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME  = "tasmota-rule"
_API_DOCS_URL  = "https://tasmota.github.io/docs/Commands/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:e1d2d27dab3064af"
_AUTH_TYPE     = "none"


class TasmotaRuleAdapter(Adapter):
    """Scatter chunks into Tasmota device rules via HTTP REST API."""

    def __init__(
        self,
        host: str = "tasmota.local",
        *,
        password: str = "",
        rule_slot: int = 1,
        max_chunk_bytes: int = 511,
    ) -> None:
        self._host = host
        self._password = password
        self._rule_slot = rule_slot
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
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"substrate": "iot", "platform": "tasmota"},
        )

    def _base_url(self) -> str:
        return f"http://{self._host}/cm"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._get_session()
        cmd = f"Rule{self._rule_slot} {encoded_chunk}"
        params: dict = {"cmnd": cmd}
        if self._password:
            params["user"] = "admin"
            params["password"] = self._password
        async with session.get(self._base_url(), params=params) as resp:
            pass
        chunk_id = uuid.uuid4().hex[:16]
        loc = json.dumps({"chunk_id": chunk_id, "slot": self._rule_slot})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        session = await self._get_session()
        slot = json.loads(ref.location).get("slot", self._rule_slot)
        params: dict = {"cmnd": f"Rule{slot}"}
        if self._password:
            params["user"] = "admin"
            params["password"] = self._password
        async with session.get(self._base_url(), params=params) as resp:
            resp.raise_for_status()
            data = await resp.json()
            return data.get(f"Rule{slot}", "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._cache:
            return False
        self._cache.pop(ref.location)
        try:
            session = await self._get_session()
            slot = json.loads(ref.location).get("slot", self._rule_slot)
            params: dict = {"cmnd": f"Rule{slot} 0"}
            if self._password:
                params["user"] = "admin"
                params["password"] = self._password
            await session.get(self._base_url(), params=params)
        except Exception:
            pass
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            params: dict = {"cmnd": "Status 0"}
            if self._password:
                params["user"] = "admin"
                params["password"] = self._password
            async with session.get(self._base_url(), params=params) as resp:
                return resp.status in (200, 401)
        except Exception:
            return False
