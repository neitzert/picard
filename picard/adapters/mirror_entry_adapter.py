"""Mirror.xyz entry adapter -- stores chunks in Mirror entry body."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ARWEAVE_API   = "https://arweave.net"
_API_DOCS_URL  = "https://docs.mirror.xyz/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class MirrorEntryAdapter(Adapter):
    """Store chunks as Mirror.xyz entry body via Arweave."""

    NAME = "mirror-entry"

    def __init__(self, mirror_private_key: str = "") -> None:
        self._key = mirror_private_key
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={"protocol": "mirror-xyz", "field": "entry.body"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import arweave

            wallet = arweave.Wallet(self._key)
            tx = arweave.Transaction(wallet, data=encoded_chunk.encode())
            tx.add_tag("App-Name", "MirrorXYZ")
            tx.add_tag("Content-Type", "text/markdown")
            tx.sign()
            tx.send()
            return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"tx_id": tx.id}))
        except ImportError:
            return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"chunk": encoded_chunk}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        if "chunk" in data:
            return data["chunk"]
        session = await self._ensure_session()
        async with session.get(f"{_ARWEAVE_API}/{data['tx_id']}") as resp:
            return await resp.text()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.get(f"{_ARWEAVE_API}/info") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
