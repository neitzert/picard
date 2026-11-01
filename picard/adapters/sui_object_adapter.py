"""Sui object adapter -- stores chunks in Sui Move object fields.

Uses the Sui JSON-RPC API to call a deployed PicardStore Move module
that stores chunks in a shared object.

Requires: pip install picard-store[sui]  (pysui)
"""

from __future__ import annotations

import asyncio
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "sui-object"
_API_DOCS_URL  = "https://docs.sui.io/sui-api-ref"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:9d4bc6ab94254060"
_AUTH_TYPE     = "none"
_TESTNET_RPC = "https://fullnode.testnet.sui.io:443"
_DEVNET_RPC = "https://fullnode.devnet.sui.io:443"


class SuiObjectAdapter(Adapter):
    """Scatter chunks into Sui Move object storage."""

    def __init__(
        self,
        *,
        rpc_url: str = "",
        private_key: str = "",
        store_object_id: str = "",
        package_id: str = "",
        network: str = "testnet",
        max_chunk_bytes: int = 2048,
    ) -> None:
        self._rpc_url = rpc_url or (_TESTNET_RPC if network == "testnet" else _DEVNET_RPC)
        self._private_key = private_key
        self._store_object_id = store_object_id
        self._package_id = package_id
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=15,
            tags={
                "requires": "pysui",
                "substrate": "sui-object",
                "network": self._network,
            },
        )

    async def _rpc(self, method: str, params: list) -> object:
        try:
            import httpx
        except ImportError:
            raise ImportError("httpx required")
        payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(self._rpc_url, json=payload)
            r.raise_for_status()
            result = r.json()
            if "error" in result:
                raise RuntimeError(result["error"])
            return result.get("result")

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key or not self._store_object_id:
            raise RuntimeError("private_key and store_object_id are required")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        def _submit():
            try:
                from pysui import SuiConfig, SyncClient
                from pysui.sui.sui_txn import SyncTransaction
                from pysui.sui.sui_types.scalars import SuiString, ObjectID
            except ImportError:
                raise ImportError("pysui required: pip install pysui")
            cfg = SuiConfig.user_config(rpc_url=self._rpc_url)
            client = SyncClient(cfg)
            txn = SyncTransaction(client=client)
            chunk_id = f"{self._store_object_id}:{hash(encoded_chunk) & 0xFFFFFFFF:08x}"
            txn.move_call(
                target=f"{self._package_id}::picard_store::store",
                arguments=[
                    ObjectID(self._store_object_id),
                    SuiString(chunk_id),
                    SuiString(encoded_chunk),
                ],
            )
            result = txn.execute()
            digest = result.result_data.digest
            return chunk_id, digest

        chunk_id, digest = await asyncio.to_thread(_submit)
        location = f"sui-object://{chunk_id}?digest={digest}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raw = ref.location.removeprefix("sui-object://")
        chunk_id = raw.split("?")[0]
        obj_id = chunk_id.split(":")[0]
        result = await self._rpc(
            "sui_getObject",
            [obj_id, {"showContent": True, "showType": True}],
        )
        if not result:
            raise KeyError(f"object not found: {obj_id}")
        fields = result.get("data", {}).get("content", {}).get("fields", {})
        chunks = fields.get("chunks", {}).get("fields", {}).get("contents", [])
        for entry in chunks:
            if entry.get("fields", {}).get("key") == chunk_id:
                chunk = entry["fields"]["value"]
                self._registry[ref.location] = chunk
                return chunk
        raise KeyError(f"chunk {chunk_id} not found in object {obj_id}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location in self._registry:
            del self._registry[ref.location]
            return True
        return False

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
            result = await self._rpc("sui_getLatestCheckpointSequenceNumber", [])
            return result is not None
        except Exception:
            return False
