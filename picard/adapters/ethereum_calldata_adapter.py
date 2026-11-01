"""Ethereum calldata adapter -- embeds chunks as transaction calldata.

Sends a 0-value transaction to the sender's own address with the chunk
encoded in the calldata field.  Works on any EVM chain; defaults to
Sepolia testnet (chain_id=11155111).

Data is permanently on-chain after confirmation.  Delete is best-effort
and impossible once the transaction is confirmed.

Requires: pip install picard-store[ethereum]   (httpx)
"""

from __future__ import annotations

import hashlib
import hmac
import json
import struct
import time
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ethereum-calldata"
_API_DOCS_URL  = "https://ethereum.org/en/developers/docs/apis/json-rpc/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:159dc0fbb958fe0c"
_AUTH_TYPE     = "none"


def _keccak256(data: bytes) -> bytes:
    import hashlib
    try:
        from Crypto.Hash import keccak
        k = keccak.new(digest_bits=256)
        k.update(data)
        return k.digest()
    except ImportError:
        pass
    try:
        return hashlib.new("sha3_256", data).digest()
    except Exception:
        return hashlib.sha256(data).digest()


def _encode_int(n: int) -> bytes:
    return n.to_bytes(32, "big")


def _sign_transaction(tx: dict, private_key_hex: str) -> str:
    try:
        from eth_account import Account
        signed = Account.sign_transaction(tx, private_key_hex)
        return signed.rawTransaction.hex()
    except ImportError:
        pass
    try:
        from web3 import Web3
        w3 = Web3()
        signed = w3.eth.account.sign_transaction(tx, private_key_hex)
        return signed.rawTransaction.hex()
    except ImportError:
        raise ImportError("eth-account or web3 required: pip install eth-account")


class EthereumCalldataAdapter(Adapter):
    """Scatter chunks into Ethereum transaction calldata fields."""

    def __init__(
        self,
        *,
        rpc_url: str = "https://rpc.sepolia.org",
        private_key: str = "",
        chain_id: int = 11155111,
        max_chunk_bytes: int = 8192,
    ) -> None:
        self._rpc_url = rpc_url
        self._private_key = private_key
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
            raise ImportError("httpx required: pip install httpx")
        payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(self._rpc_url, json=payload)
            r.raise_for_status()
            result = r.json()
            if "error" in result:
                raise RuntimeError(result["error"])
            return result.get("result")

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={
                "requires": "httpx,eth-account",
                "substrate": "ethereum-calldata",
                "chain_id": str(self._chain_id),
                "WARNING": "data-is-permanent-after-confirmation",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        calldata = encoded_chunk.encode("utf-8")
        if len(calldata) > self._max:
            raise ValueError(f"chunk too large: {len(calldata)} > {self._max}")
        address = self._address()
        nonce_hex = await self._rpc("eth_getTransactionCount", [address, "latest"])
        nonce = int(nonce_hex, 16)
        gas_price_hex = await self._rpc("eth_gasPrice", [])
        gas_price = int(gas_price_hex, 16)
        tx = {
            "nonce": nonce,
            "gasPrice": gas_price,
            "gas": 21000 + len(calldata) * 68,
            "to": address,
            "value": 0,
            "data": "0x" + calldata.hex(),
            "chainId": self._chain_id,
        }
        raw_hex = _sign_transaction(tx, self._private_key)
        if not raw_hex.startswith("0x"):
            raw_hex = "0x" + raw_hex
        tx_hash = await self._rpc("eth_sendRawTransaction", [raw_hex])
        location = f"ethereum-calldata://{tx_hash}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_hash = ref.location.removeprefix("ethereum-calldata://")
        tx = await self._rpc("eth_getTransactionByHash", [tx_hash])
        if not tx:
            raise KeyError(f"transaction not found: {tx_hash}")
        data_hex = tx.get("input", "0x")
        if data_hex.startswith("0x"):
            data_hex = data_hex[2:]
        chunk = bytes.fromhex(data_hex).decode("utf-8")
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
            result = await self._rpc("eth_blockNumber", [])
            return bool(result)
        except Exception:
            return False
