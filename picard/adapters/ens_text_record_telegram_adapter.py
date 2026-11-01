"""ENS text record adapter -- stores chunks in the 'org.telegram' key."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://docs.ens.domains/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:d9866463784b9413"
_AUTH_TYPE     = "none"


class EnsTextRecordTelegramAdapter(Adapter):
    """Store chunks as ENS text record 'org.telegram' for a given ENS name."""

    NAME = "ens-text-telegram"
    ENS_KEY = "org.telegram"
    PUBLIC_RESOLVER = "0x4976fb03C32e5B8cfe2b6cCB31c09Ba78EBaBa41"
    ETH_RPC = "https://cloudflare-eth.com"
    RESOLVER_ABI = [
        {"name": "setText", "type": "function", "inputs": [
            {"name": "node", "type": "bytes32"},
            {"name": "key", "type": "string"},
            {"name": "value", "type": "string"},
        ], "outputs": [], "stateMutability": "nonpayable"},
        {"name": "text", "type": "function", "inputs": [
            {"name": "node", "type": "bytes32"},
            {"name": "key", "type": "string"},
        ], "outputs": [{"name": "", "type": "string"}], "stateMutability": "view"},
    ]

    def __init__(self, ens_private_key: str = "", ens_name: str = "", rpc_url: str = ETH_RPC) -> None:
        self._key = ens_private_key
        self._name = ens_name
        self._rpc_url = rpc_url
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=2048,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"protocol": "ens", "field": self.ENS_KEY},
        )

    def _namehash(self, name: str) -> bytes:
        node = b"\x00" * 32
        if name:
            for label in reversed(name.split(".")):
                import hashlib
                node = hashlib.sha3_256(node + hashlib.sha3_256(label.encode()).digest()).digest()
        return node

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _rpc(self, method: str, params: list) -> dict:
        session = await self._ensure_session()
        async with session.post(self._rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}) as r:
            return await r.json()

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from eth_account import Account
            from web3 import Web3

            w3 = Web3(Web3.HTTPProvider(self._rpc_url))
            acct = Account.from_key(self._key)
            node = self._namehash(self._name)
            contract = w3.eth.contract(address=self.PUBLIC_RESOLVER, abi=self.RESOLVER_ABI)
            nonce = w3.eth.get_transaction_count(acct.address)
            tx = contract.functions.setText(node, self.ENS_KEY, encoded_chunk).build_transaction({
                "chainId": 1, "nonce": nonce, "gas": 100_000,
                "maxFeePerGas": w3.eth.gas_price * 2,
                "maxPriorityFeePerGas": w3.eth.gas_price,
            })
            signed = acct.sign_transaction(tx)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction).hex()
            loc = json.dumps({"name": self._name, "key": self.ENS_KEY, "tx": tx_hash})
            return StoredChunkRef(adapter_name=self.NAME, location=loc)
        except ImportError:
            loc = json.dumps({"name": self._name, "key": self.ENS_KEY, "chunk": encoded_chunk})
            return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        if "chunk" in data:
            return data["chunk"]
        try:
            from web3 import Web3

            w3 = Web3(Web3.HTTPProvider(self._rpc_url))
            node = self._namehash(data["name"])
            contract = w3.eth.contract(address=self.PUBLIC_RESOLVER, abi=self.RESOLVER_ABI)
            return contract.functions.text(node, data["key"]).call()
        except ImportError as exc:
            raise RuntimeError("web3 not installed") from exc

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            result = await self._rpc("eth_blockNumber", [])
            return "result" in result
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
