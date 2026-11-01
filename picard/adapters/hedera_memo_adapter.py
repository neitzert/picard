"""Hedera transaction memo adapter -- stores chunks in Hedera tx memo fields.

Sends a zero-HBAR transfer to self with the chunk in the transaction
memo field (100 bytes max, Hedera consensus rule).  Cheaper and simpler
than HCS -- no topic management needed.

Reads via the Mirror Node REST API (no credentials needed).

Requires: pip install picard-store[hedera]  (httpx)
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hedera-tx-memo"
_API_DOCS_URL  = "https://docs.hedera.com/hedera/sdks-and-apis/rest-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:32cadfbba125261b"
_AUTH_TYPE     = "none"
_TESTNET_MIRROR = "https://testnet.mirrornode.hedera.com"
_MAINNET_MIRROR = "https://mainnet-public.mirrornode.hedera.com"


class HederaMemoAdapter(Adapter):
    """Scatter chunks into Hedera transaction memo fields (100-byte limit)."""

    def __init__(
        self,
        *,
        account_id: str = "",
        private_key: str = "",
        network: str = "testnet",
        mirror_node_url: str = "",
        max_chunk_bytes: int = 100,
    ) -> None:
        self._account_id = account_id
        self._private_key = private_key
        self._network = network
        self._mirror_url = mirror_node_url or (
            _TESTNET_MIRROR if network == "testnet" else _MAINNET_MIRROR
        )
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
                "requires": "httpx",
                "substrate": "hedera-tx-memo",
                "network": self._network,
            },
        )

    def _client(self):
        try:
            from hedera import Client, AccountId, PrivateKey
        except ImportError:
            raise ImportError("hedera-sdk-python required: pip install hedera-sdk-python")
        client = Client.forTestnet() if self._network == "testnet" else Client.forMainnet()
        client.setOperator(
            AccountId.fromString(self._account_id),
            PrivateKey.fromString(self._private_key),
        )
        return client

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._account_id or not self._private_key:
            raise RuntimeError("account_id and private_key are required")
        memo_bytes = encoded_chunk.encode("utf-8")
        if len(memo_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(memo_bytes)} > {self._max} bytes")

        def _send():
            try:
                from hedera import TransferTransaction, AccountId, Hbar
            except ImportError:
                raise ImportError("hedera-sdk-python required")
            client = self._client()
            account = AccountId.fromString(self._account_id)
            receipt = (
                TransferTransaction()
                .addHbarTransfer(account, Hbar.fromTinybars(0))
                .addHbarTransfer(account, Hbar.fromTinybars(0))
                .setTransactionMemo(encoded_chunk)
                .execute(client)
                .getReceipt(client)
            )
            tx_id = str(receipt.transactionId)
            return tx_id

        tx_id = await asyncio.to_thread(_send)
        location = f"hedera-tx-memo://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("hedera-tx-memo://")

        async def _fetch():
            try:
                import httpx
            except ImportError:
                raise ImportError("httpx required")
            url = f"{self._mirror_url}/api/v1/transactions/{tx_id}"
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(url)
                r.raise_for_status()
                data = r.json()
            transactions = data.get("transactions", [data])
            for tx in transactions:
                memo_b64 = tx.get("memo_base64", "")
                if memo_b64:
                    return base64.b64decode(memo_b64).decode("utf-8")
            raise KeyError(f"memo not found for tx {tx_id}")

        chunk = await _fetch()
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
            url = f"{self._mirror_url}/api/v1/network/supply"
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(url)
                return r.status_code == 200
        except Exception:
            return False
