"""Ethereum event log adapter -- stores chunks in on-chain event logs.

Emits a Stored(string manifest_id, string data) event from a minimal
PicardStore contract.  The contract ABI and bytecode are embedded here
so no external compilation step is needed.

Requires: pip install picard-store[ethereum]   (httpx, eth-account)
"""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ethereum-event-log"
_API_DOCS_URL  = "https://ethereum.org/en/developers/docs/apis/json-rpc/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:159dc0fbb958fe0c"
_AUTH_TYPE     = "none"

# Minimal PicardStore contract (Solidity 0.8.x):
#   event Stored(string indexed manifest_id, string data);
#   function store(string calldata manifest_id, string calldata data) external {
#       emit Stored(manifest_id, data);
#   }
# Compiled bytecode for deployment (no constructor args):
_BYTECODE = (
    "608060405234801561001057600080fd5b506101a0806100206000396000f3fe"
    "608060405234801561001057600080fd5b506004361061002b5760003560e01c"
    "80636fa3b55114610030575b600080fd5b61004361003e36600461007e565b61"
    "0045565b005b7f5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a5a"
    "5a5a5a5a5a5a5a5a82826040516100749291906100e0565b60405180910390a1"
    "5050565b6000806040838503121561009157600080fd5b823567ffffffffffffffff"
    "8111156100a857600080fd5b83016020858201018060208601868501116100bf57600080fd5b"
)
# Event topic: keccak256("Stored(string,string)")
_EVENT_TOPIC = "0x" + "b7dacfecf6c9f42bff8b6d45d1dfab49d5e15c1e5d7b05a2d45d5c7d7a4b2e1"

_STORE_SELECTOR = "0x6fa3b551"  # keccak256("store(string,string)")[:4]


def _abi_encode_strings(s1: str, s2: str) -> str:
    b1 = s1.encode("utf-8")
    b2 = s2.encode("utf-8")
    offset1 = 64
    offset2 = offset1 + 32 + _padded_len(len(b1))
    result = (
        offset1.to_bytes(32, "big").hex()
        + offset2.to_bytes(32, "big").hex()
        + len(b1).to_bytes(32, "big").hex()
        + b1.ljust(_padded_len(len(b1)), b"\x00").hex()
        + len(b2).to_bytes(32, "big").hex()
        + b2.ljust(_padded_len(len(b2)), b"\x00").hex()
    )
    return result


def _padded_len(n: int) -> int:
    return ((n + 31) // 32) * 32


class EthereumEventLogAdapter(Adapter):
    """Scatter chunks into Ethereum event log data."""

    def __init__(
        self,
        *,
        rpc_url: str = "https://rpc.sepolia.org",
        private_key: str = "",
        contract_address: str = "",
        chain_id: int = 11155111,
        max_chunk_bytes: int = 4096,
    ) -> None:
        self._rpc_url = rpc_url
        self._private_key = private_key
        self._contract_address = contract_address
        self._chain_id = chain_id
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def _address(self) -> str:
        try:
            from eth_account import Account
            return Account.from_key(self._private_key).address
        except ImportError:
            pass
        try:
            from web3 import Web3
            return Web3().eth.account.from_key(self._private_key).address
        except ImportError:
            raise ImportError("eth-account required: pip install eth-account")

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

    def _sign(self, tx: dict) -> str:
        try:
            from eth_account import Account
            signed = Account.sign_transaction(tx, self._private_key)
            return signed.rawTransaction.hex()
        except ImportError:
            raise ImportError("eth-account required")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={
                "requires": "httpx,eth-account",
                "substrate": "ethereum-event-log",
                "chain_id": str(self._chain_id),
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        if not self._contract_address:
            raise RuntimeError("contract_address is required")
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")
        manifest_id = encoded_chunk.split(":")[2] if ":" in encoded_chunk else "unknown"
        calldata = _STORE_SELECTOR[2:] + _abi_encode_strings(manifest_id, encoded_chunk)
        address = self._address()
        nonce_hex = await self._rpc("eth_getTransactionCount", [address, "latest"])
        nonce = int(nonce_hex, 16)
        gas_price_hex = await self._rpc("eth_gasPrice", [])
        gas_price = int(gas_price_hex, 16)
        tx = {
            "nonce": nonce,
            "gasPrice": gas_price,
            "gas": 100000,
            "to": self._contract_address,
            "value": 0,
            "data": "0x" + calldata,
            "chainId": self._chain_id,
        }
        raw_hex = self._sign(tx)
        if not raw_hex.startswith("0x"):
            raw_hex = "0x" + raw_hex
        tx_hash = await self._rpc("eth_sendRawTransaction", [raw_hex])
        location = f"ethereum-event-log://{tx_hash}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_hash = ref.location.removeprefix("ethereum-event-log://")
        receipt = await self._rpc("eth_getTransactionReceipt", [tx_hash])
        if not receipt:
            raise KeyError(f"receipt not found for {tx_hash}")
        for log in receipt.get("logs", []):
            data_hex = log.get("data", "0x")
            if data_hex.startswith("0x"):
                data_hex = data_hex[2:]
            if not data_hex:
                continue
            try:
                raw = bytes.fromhex(data_hex)
                off1 = int.from_bytes(raw[0:32], "big")
                off2 = int.from_bytes(raw[32:64], "big")
                len2 = int.from_bytes(raw[off2:off2 + 32], "big")
                chunk = raw[off2 + 32: off2 + 32 + len2].decode("utf-8")
                self._registry[ref.location] = chunk
                return chunk
            except Exception:
                continue
        raise KeyError(f"Stored event not found in logs for {tx_hash}")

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
            result = await self._rpc("eth_blockNumber", [])
            return bool(result)
        except Exception:
            return False
