"""Arweave NFT metadata adapter -- stores chunks in Arweave NFT metadata description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ARWEAVE_API = "https://arweave.net"
_API_DOCS_URL  = "https://docs.arweave.org/developers/arweave-node-server/http-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class ArweaveNftMetadataAdapter(Adapter):
    """Store chunks in Arweave-stored NFT metadata description field."""

    NAME = "arweave-nft-metadata"

    def __init__(self, arweave_wallet_json: str = "") -> None:
        self._wallet_json = arweave_wallet_json
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=65_536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"protocol": "arweave", "field": "nft-metadata.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import arweave

            wallet = arweave.Wallet.from_data(json.loads(self._wallet_json))
            metadata = {"name": "PICARD Chunk", "description": encoded_chunk, "image": ""}
            tx = arweave.Transaction(wallet, data=json.dumps(metadata).encode())
            tx.add_tag("Content-Type", "application/json")
            tx.add_tag("App-Name", "PICARD")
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
            metadata = await resp.json()
        return metadata["description"]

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
