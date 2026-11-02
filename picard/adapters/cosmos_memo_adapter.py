"""Cosmos memo adapter -- stores chunks in Cosmos SDK transaction memo fields.

Sends a zero-value MsgSend transaction to self with the chunk in the memo
field (up to 256 bytes by default, chain-dependent).  Reads use the
REST API to look up the transaction by hash.

Requires: pip install picard-store[cosmos]  (cosmpy)
"""

from __future__ import annotations

import asyncio
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "cosmos-memo"
_API_DOCS_URL  = "https://docs.cosmos.network/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class CosmosMemoAdapter(Adapter):
    """Scatter chunks into Cosmos SDK transaction memo fields."""

    def __init__(
        self,
        *,
        rpc_url: str = "https://rpc.sentry-01.theta-testnet.polypore.xyz:443",
        rest_url: str = "https://rest.sentry-01.theta-testnet.polypore.xyz",
        chain_id: str = "theta-testnet-001",
        mnemonic: str = "",
        denom: str = "uatom",
        max_chunk_bytes: int = 256,
    ) -> None:
        self._rpc_url = rpc_url
        from picard.netsafe import require_http_url
        self._rest_url = require_http_url(rest_url, "cosmos rest_url")
        self._chain_id = chain_id
        self._mnemonic = mnemonic
        self._denom = denom
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={
                "requires": "cosmpy",
                "substrate": "cosmos-memo",
                "chain_id": self._chain_id,
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._mnemonic:
            raise RuntimeError("mnemonic is required")
        memo_bytes = encoded_chunk.encode("utf-8")
        if len(memo_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(memo_bytes)} > {self._max}")

        def _send():
            try:
                from cosmpy.aerial.client import LedgerClient, NetworkConfig
                from cosmpy.aerial.wallet import LocalWallet
                from cosmpy.crypto.keypairs import Secp256k1
            except ImportError:
                raise ImportError("cosmpy required: pip install cosmpy")

            cfg = NetworkConfig(
                chain_id=self._chain_id,
                url=f"rest+{self._rest_url}",
                fee_minimum_gas_price=1,
                fee_denomination=self._denom,
                staking_denomination=self._denom,
            )
            client = LedgerClient(cfg)
            wallet = LocalWallet.from_mnemonic(self._mnemonic)
            address = str(wallet.address())
            tx = client.send_tokens(
                destination=address,
                amount=0,
                denom=self._denom,
                sender=wallet,
                memo=encoded_chunk,
            )
            tx.wait_to_complete()
            return tx.tx_hash

        tx_hash = await asyncio.to_thread(_send)
        location = f"cosmos-memo://{tx_hash}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_hash = ref.location.removeprefix("cosmos-memo://")

        def _fetch():
            try:
                import httpx
                import asyncio as _asyncio
            except ImportError:
                raise ImportError("httpx required")
            import urllib.request
            url = f"{self._rest_url}/cosmos/tx/v1beta1/txs/{tx_hash}"
            with urllib.request.urlopen(url, timeout=15) as resp:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
                data = json.loads(resp.read())
            return data["tx"]["body"]["memo"]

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
                import urllib.request
                url = f"{self._rest_url}/cosmos/base/tendermint/v1beta1/syncing"
                with urllib.request.urlopen(url, timeout=5) as resp:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
                    return resp.status == 200
            except Exception:
                return False
        return await asyncio.to_thread(_check)
