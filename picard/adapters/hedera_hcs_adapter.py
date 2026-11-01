"""Hedera Consensus Service adapter -- stores chunks in HCS topic messages.

Submits messages to a Hedera Consensus Service topic.  Messages are
up to 6 KB and permanently ordered in consensus history.  Reads via
the Mirror Node REST API (no credentials needed for reads).

Requires: pip install picard-store[hedera]  (httpx)
"""

from __future__ import annotations

import asyncio
import base64
import json
import time
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hedera-hcs"
_API_DOCS_URL  = "https://docs.hedera.com/hedera/sdks-and-apis/rest-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:32cadfbba125261b"
_AUTH_TYPE     = "none"
_MAINNET_MIRROR = "https://mainnet-public.mirrornode.hedera.com"
_TESTNET_MIRROR = "https://testnet.mirrornode.hedera.com"
_MAINNET_GRPC = "https://grpc-web.myhbarwallet.com"


class HederaHCSAdapter(Adapter):
    """Scatter chunks into Hedera Consensus Service topic messages."""

    def __init__(
        self,
        *,
        account_id: str = "",
        private_key: str = "",
        topic_id: str = "",
        network: str = "testnet",
        mirror_node_url: str = "",
        max_chunk_bytes: int = 6144,
    ) -> None:
        self._account_id = account_id
        self._private_key = private_key
        self._topic_id = topic_id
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
            ordered=True,
            rate_limit_per_min=15,
            tags={
                "requires": "httpx",
                "substrate": "hedera-hcs",
                "network": self._network,
            },
        )

    def _client(self):
        try:
            from hedera import Client, AccountId, PrivateKey
        except ImportError:
            raise ImportError(
                "hedera-sdk-python required: pip install hedera-sdk-python"
            )
        client = Client.forTestnet() if self._network == "testnet" else Client.forMainnet()
        client.setOperator(
            AccountId.fromString(self._account_id),
            PrivateKey.fromString(self._private_key),
        )
        return client

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._account_id or not self._private_key or not self._topic_id:
            raise RuntimeError("account_id, private_key, and topic_id are required")
        msg_bytes = encoded_chunk.encode("utf-8")
        if len(msg_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(msg_bytes)} > {self._max}")

        def _submit():
            try:
                from hedera import TopicMessageSubmitTransaction, TopicId
            except ImportError:
                raise ImportError("hedera-sdk-python required")
            client = self._client()
            receipt = (
                TopicMessageSubmitTransaction()
                .setTopicId(TopicId.fromString(self._topic_id))
                .setMessage(msg_bytes)
                .execute(client)
                .getReceipt(client)
            )
            seq = str(receipt.topicSequenceNumber)
            ts = str(time.time())
            return f"{self._topic_id}@{seq}"

        location_id = await asyncio.to_thread(_submit)
        location = f"hedera-hcs://{location_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raw = ref.location.removeprefix("hedera-hcs://")
        topic_id, seq = raw.split("@", 1)

        async def _fetch():
            try:
                import httpx
            except ImportError:
                raise ImportError("httpx required")
            url = f"{self._mirror_url}/api/v1/topics/{topic_id}/messages/{seq}"
            async with httpx.AsyncClient(timeout=15) as client:
                r = await client.get(url)
                r.raise_for_status()
                data = r.json()
            msg_b64 = data.get("message", "")
            return base64.b64decode(msg_b64).decode("utf-8")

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
