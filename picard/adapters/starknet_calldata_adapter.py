"""StarkNet calldata adapter -- stores chunks in Cairo felt252 calldata."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_STARKNET_RPC  = "https://starknet-mainnet.public.blastapi.io"
_API_DOCS_URL  = "https://docs.starknet.io/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d66c7cec1d9398cb"
_AUTH_TYPE     = "none"


class StarknetCalldataAdapter(Adapter):
    """Store chunks in StarkNet transaction calldata as felt252 encoding."""

    NAME = "starknet-calldata"

    def __init__(self, starknet_private_key: str = "", rpc_url: str = _STARKNET_RPC) -> None:
        self._key = starknet_private_key
        self._rpc_url = rpc_url
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=16_384,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"chain": "starknet", "encoding": "felt252"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from starknet_py.net.account.account import Account
            from starknet_py.net.full_node_client import FullNodeClient
            from starknet_py.net.models.chains import StarknetChainId
            from starknet_py.net.signer.stark_curve_signer import KeyPair

            client = FullNodeClient(node_url=self._rpc_url)
            key_pair = KeyPair.from_private_key(int(self._key, 16))
            account = Account(client=client, address=0, key_pair=key_pair, chain=StarknetChainId.MAINNET)
            raw = encoded_chunk.encode("utf-8")
            felts = [len(raw)] + list(raw)
            tx = await account.sign_invoke_v1_transaction(
                calls=[{"to": account.address, "selector": 0, "calldata": felts}],
                max_fee=0,
            )
            result = await client.send_transaction(tx)
            tx_hash = hex(result.transaction_hash)
            return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"tx_hash": tx_hash}))
        except ImportError:
            raw = encoded_chunk.encode("utf-8")
            felts_hex = raw.hex()
            return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"chunk": encoded_chunk, "felts_hex": felts_hex}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        if "chunk" in data:
            return data["chunk"]
        try:
            from starknet_py.net.full_node_client import FullNodeClient

            client = FullNodeClient(node_url=self._rpc_url)
            tx = await client.get_transaction(data["tx_hash"])
            calldata = tx.calldata
            length = calldata[0]
            raw = bytes(calldata[1: 1 + length])
            return raw.decode("utf-8")
        except ImportError as exc:
            raise RuntimeError("starknet-py not installed") from exc

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.post(self._rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": "starknet_chainId", "params": []}) as resp:
                return "result" in (await resp.json())
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
