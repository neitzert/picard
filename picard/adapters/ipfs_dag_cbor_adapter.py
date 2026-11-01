"""IPFS DAG-CBOR adapter -- stores chunks as IPFS DAG-CBOR nodes.

Uses the Kubo IPFS HTTP API to store chunks as DAG-CBOR nodes via
the /api/v0/dag/put endpoint.  CIDs use dag-cbor codec.

Requires: pip install picard-store[ipfs,cbor]  (httpx, cbor2)
"""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ipfs-dag-cbor"
_API_DOCS_URL  = "https://docs.ipfs.tech/reference/kubo/rpc/"
_API_VERSION   = "v0.29"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:bfa027706e5c6475"
_AUTH_TYPE     = "none"


class IPFSDagCborAdapter(Adapter):
    """Scatter chunks into IPFS DAG-CBOR nodes."""

    def __init__(
        self,
        *,
        ipfs_api: str = "http://localhost:5001",
        pin: bool = True,
        max_chunk_bytes: int = 256 * 1024,
    ) -> None:
        self._api = ipfs_api.rstrip("/")
        self._pin = pin
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=self._pin,
            ordered=False,
            tags={
                "requires": "httpx,cbor2",
                "substrate": "ipfs-dag-cbor",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import httpx
            import cbor2
        except ImportError:
            raise ImportError("httpx and cbor2 required: pip install httpx cbor2")
        payload = encoded_chunk.encode("utf-8")
        if len(payload) > self._max:
            raise ValueError(f"chunk too large: {len(payload)} > {self._max}")
        cbor_data = cbor2.dumps({"chunk": encoded_chunk})
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self._api}/api/v0/dag/put",
                params={"input-codec": "dag-cbor", "store-codec": "dag-cbor", "pin": str(self._pin).lower()},
                content=cbor_data,
                headers={"Content-Type": "application/octet-stream"},
            )
            r.raise_for_status()
            result = r.json()
        cid = result.get("Cid", {}).get("/", "") or result.get("cid", "")
        location = f"ipfs-dag-cbor://{cid}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        cid = ref.location.removeprefix("ipfs-dag-cbor://")
        try:
            import httpx
            import cbor2
        except ImportError:
            raise ImportError("httpx and cbor2 required")
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(
                f"{self._api}/api/v0/dag/get",
                params={"arg": cid, "output-codec": "dag-cbor"},
            )
            r.raise_for_status()
            node = cbor2.loads(r.content)
        chunk = node.get("chunk", "")
        self._registry[ref.location] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
        if self._pin:
            cid = ref.location.removeprefix("ipfs-dag-cbor://")
            try:
                import httpx
                async with httpx.AsyncClient(timeout=15) as client:
                    await client.post(
                        f"{self._api}/api/v0/pin/rm",
                        params={"arg": cid},
                    )
            except Exception:
                pass
        del self._registry[ref.location]
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        refs = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    refs.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return refs

    async def health_check(self) -> bool:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.post(f"{self._api}/api/v0/id")
                return r.status_code == 200
        except Exception:
            return False
