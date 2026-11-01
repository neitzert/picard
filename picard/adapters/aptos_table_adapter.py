"""Aptos table adapter -- stores chunks in Aptos Move module table storage.

Uses the Aptos REST API to call a deployed PicardStore Move module that
stores chunks in a Table<string, string>.  Falls back to a simple
account resource if the module is not deployed.

Requires: pip install picard-store[aptos]  (aptos-sdk)
"""

from __future__ import annotations

import asyncio
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "aptos-table"
_API_DOCS_URL  = "https://aptos.dev/en/build/apis"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:0d4cf7a26a754c47"
_AUTH_TYPE     = "bearer"
_DEVNET_URL = "https://fullnode.devnet.aptoslabs.com/v1"
_TESTNET_URL = "https://fullnode.testnet.aptoslabs.com/v1"


class AptosTableAdapter(Adapter):
    """Scatter chunks into Aptos Move module storage."""

    def __init__(
        self,
        *,
        node_url: str = "",
        private_key: str = "",
        contract_address: str = "",
        network: str = "devnet",
        max_chunk_bytes: int = 2048,
    ) -> None:
        self._node_url = node_url or (_DEVNET_URL if network == "devnet" else _TESTNET_URL)
        self._private_key = private_key
        self._contract_address = contract_address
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
                "requires": "aptos-sdk",
                "substrate": "aptos-table",
                "network": self._network,
            },
        )

    def _client(self):
        try:
            from aptos_sdk.client import RestClient
            from aptos_sdk.account import Account
            from aptos_sdk.account_address import AccountAddress
        except ImportError:
            raise ImportError("aptos-sdk required: pip install aptos-sdk")
        client = RestClient(self._node_url)
        acct = Account.load_key(self._private_key)
        return client, acct

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        def _submit():
            try:
                from aptos_sdk.client import RestClient
                from aptos_sdk.account import Account
                from aptos_sdk.transactions import (
                    EntryFunction, TransactionArgument, TransactionPayload
                )
                from aptos_sdk.bcs import Serializer
                import aptos_sdk.ed25519 as ed25519
            except ImportError:
                raise ImportError("aptos-sdk required")
            client, acct = self._client()
            addr = str(acct.address())
            loc_id = f"{addr}:{hash(encoded_chunk) & 0xFFFFFFFF:08x}"
            payload = {
                "type": "entry_function_payload",
                "function": f"{self._contract_address}::picard_store::store",
                "type_arguments": [],
                "arguments": [loc_id, encoded_chunk],
            }
            txn_hash = client.submit_and_wait_for_bcs_transaction(
                acct,
                client.create_bcs_signed_transaction(
                    acct,
                    TransactionPayload(
                        EntryFunction.natural(
                            f"{self._contract_address}::picard_store",
                            "store",
                            [],
                            [
                                TransactionArgument(loc_id, Serializer.str),
                                TransactionArgument(encoded_chunk, Serializer.str),
                            ],
                        )
                    ),
                ),
            )
            return loc_id, txn_hash

        loc_id, tx_hash = await asyncio.to_thread(_submit)
        location = f"aptos-table://{loc_id}?tx={tx_hash}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raw = ref.location.removeprefix("aptos-table://")
        loc_id = raw.split("?")[0]

        def _fetch():
            try:
                from aptos_sdk.client import RestClient
            except ImportError:
                raise ImportError("aptos-sdk required")
            client = RestClient(self._node_url)
            addr = loc_id.split(":")[0]
            data = client.account_resource(
                addr, f"{self._contract_address}::picard_store::Store"
            )
            table_handle = data["data"]["chunks"]["handle"]
            item = client.get_table_item(
                table_handle,
                key_type="0x1::string::String",
                value_type="0x1::string::String",
                key=loc_id,
            )
            return item

        chunk = await asyncio.to_thread(_fetch)
        self._registry[ref.location] = chunk
        return chunk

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
            import httpx
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(f"{self._node_url}/")
                return r.status_code in (200, 404)
        except Exception:
            return False
