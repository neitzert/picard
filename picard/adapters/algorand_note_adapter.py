"""Algorand note-field adapter -- stores chunks in Algorand transaction notes.

Sends a zero-value payment transaction to self with the chunk embedded
in the note field (up to 1024 bytes).  Reads use the Algorand Indexer
to search by note prefix.

Requires: pip install picard-store[algorand]  (py-algorand-sdk)
"""

from __future__ import annotations

import asyncio
import base64
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "algorand-note"
_API_DOCS_URL  = "https://developer.algorand.org/docs/rest-apis/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class AlgorandNoteAdapter(Adapter):
    """Scatter chunks into Algorand transaction note fields."""

    def __init__(
        self,
        *,
        algod_token: str = "",
        algod_address: str = "https://testnet-api.algonode.cloud",
        indexer_address: str = "https://testnet-idx.algonode.cloud",
        private_key: str = "",
        network: str = "testnet",
        max_chunk_bytes: int = 1024,
    ) -> None:
        self._algod_token = algod_token
        self._algod_address = algod_address
        self._indexer_address = indexer_address
        self._private_key = private_key
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def _client(self):
        try:
            from algosdk.v2client import algod
        except ImportError:
            raise ImportError("py-algorand-sdk required: pip install py-algorand-sdk")
        return algod.AlgodClient(
            self._algod_token, self._algod_address, headers={"User-Agent": "picard"}
        )

    def _indexer(self):
        try:
            from algosdk.v2client import indexer
        except ImportError:
            raise ImportError("py-algorand-sdk required: pip install py-algorand-sdk")
        return indexer.IndexerClient(
            self._algod_token, self._indexer_address, headers={"User-Agent": "picard"}
        )

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={
                "requires": "py-algorand-sdk",
                "substrate": "algorand-note",
                "network": self._network,
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        note_bytes = encoded_chunk.encode("utf-8")
        if len(note_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(note_bytes)} > {self._max}")

        def _send():
            try:
                from algosdk import account, transaction
                from algosdk.v2client import algod
            except ImportError:
                raise ImportError("py-algorand-sdk required")
            client = self._client()
            address = account.address_from_private_key(self._private_key)
            params = client.suggested_params()
            txn = transaction.PaymentTxn(
                sender=address,
                sp=params,
                receiver=address,
                amt=0,
                note=note_bytes,
            )
            signed = txn.sign(self._private_key)
            tx_id = client.send_transaction(signed)
            return tx_id

        tx_id = await asyncio.to_thread(_send)
        location = f"algorand-note://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("algorand-note://")

        def _fetch():
            try:
                from algosdk.v2client import algod
            except ImportError:
                raise ImportError("py-algorand-sdk required")
            client = self._client()
            info = client.pending_transaction_info(tx_id)
            note_b64 = info.get("txn", {}).get("txn", {}).get("note", "")
            if note_b64:
                return base64.b64decode(note_b64).decode("utf-8")
            idx = self._indexer()
            tx = idx.transaction(tx_id)
            note_b64 = tx.get("transaction", {}).get("note", "")
            return base64.b64decode(note_b64).decode("utf-8")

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
        def _check():
            try:
                client = self._client()
                client.status()
                return True
            except Exception:
                return False
        return await asyncio.to_thread(_check)
