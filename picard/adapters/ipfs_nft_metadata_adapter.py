"""IPFS NFT metadata adapter -- stores chunks in metadata description pinned to IPFS."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_PINATA_API = "https://api.pinata.cloud"
_API_DOCS_URL  = "https://docs.ipfs.tech/reference/kubo/rpc/"
_API_VERSION   = "v0.29"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:bfa027706e5c6475"
_AUTH_TYPE     = "none"


class IpfsNftMetadataAdapter(Adapter):
    """Store chunks in IPFS-pinned NFT metadata JSON description field."""

    NAME = "ipfs-nft-metadata"

    def __init__(self, pinata_jwt: str = "") -> None:
        self._jwt = pinata_jwt
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=32_768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"protocol": "ipfs", "field": "nft-metadata.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        session = await self._ensure_session()
        metadata = {"name": "PICARD Chunk", "description": encoded_chunk, "image": "", "attributes": []}
        headers = {"Authorization": f"Bearer {self._jwt}", "Content-Type": "application/json"}
        payload = {"pinataContent": metadata, "pinataMetadata": {"name": "picard-chunk"}}
        async with session.post(f"{_PINATA_API}/pinning/pinJSONToIPFS", json=payload, headers=headers) as resp:
            data = await resp.json()
        cid = data.get("IpfsHash", "")
        if not cid:
            raise RuntimeError(f"Pinata pin failed: {data}")
        return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"cid": cid}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        session = await self._ensure_session()
        async with session.get(f"https://gateway.pinata.cloud/ipfs/{data['cid']}") as resp:
            metadata = await resp.json()
        return metadata["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        try:
            data = json.loads(ref.location)
            session = await self._ensure_session()
            headers = {"Authorization": f"Bearer {self._jwt}"}
            async with session.delete(f"{_PINATA_API}/pinning/unpin/{data['cid']}", headers=headers) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            headers = {"Authorization": f"Bearer {self._jwt}"}
            async with session.get(f"{_PINATA_API}/data/testAuthentication", headers=headers) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
