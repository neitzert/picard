"""Aragon DAO description adapter -- stores chunks in DAO description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef


_API_DOCS_URL  = "https://devs.aragon.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6e68a8354315f922"
_AUTH_TYPE     = "bearer"

class AragonDaoDescriptionAdapter(Adapter):
    """In-process adapter: encodes chunks as Aragon DAO description."""

    NAME = "aragon-dao-desc"

    def __init__(self, aragon_token: str = "", dao_address: str = "") -> None:
        self._token = aragon_token
        self._dao_address = dao_address

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=8192,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10,
            tags={"protocol": "aragon", "field": "dao.description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        loc = json.dumps({"dao": self._dao_address, "description": encoded_chunk})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        return json.loads(ref.location)["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
