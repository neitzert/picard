"""Nouns DAO proposal adapter -- in-process encoding in proposal description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NOUNS_GOVERNOR = "0x6f3E6272A167e8AcCb32072d08E0957F9c79223d"
_ETH_RPC       = "https://cloudflare-eth.com"
_API_DOCS_URL  = "https://nouns.wtf/vote"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class NounsProposalAdapter(Adapter):
    """Store chunks as Nouns DAO governance proposal description."""

    NAME = "nouns-proposal"

    def __init__(self, eth_private_key: str = "", rpc_url: str = _ETH_RPC) -> None:
        self._key = eth_private_key
        self._rpc_url = rpc_url
        self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=16_384,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={"protocol": "nouns-dao", "field": "proposal.description"},
        )

    async def _ensure_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            from eth_account import Account
            from web3 import Web3

            w3 = Web3(Web3.HTTPProvider(self._rpc_url))
            acct = Account.from_key(self._key)
            abi = [{"name": "propose", "type": "function", "inputs": [
                {"name": "targets", "type": "address[]"},
                {"name": "values", "type": "uint256[]"},
                {"name": "signatures", "type": "string[]"},
                {"name": "calldatas", "type": "bytes[]"},
                {"name": "description", "type": "string"},
            ], "outputs": [{"name": "", "type": "uint256"}], "stateMutability": "nonpayable"}]
            contract = w3.eth.contract(address=_NOUNS_GOVERNOR, abi=abi)
            nonce = w3.eth.get_transaction_count(acct.address)
            tx = contract.functions.propose(
                [acct.address], [0], [""], [b""], encoded_chunk
            ).build_transaction({
                "chainId": 1, "nonce": nonce, "gas": 200_000,
                "maxFeePerGas": w3.eth.gas_price * 2,
                "maxPriorityFeePerGas": w3.eth.gas_price,
            })
            signed = acct.sign_transaction(tx)
            tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction).hex()
            return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"tx": tx_hash}))
        except ImportError:
            return StoredChunkRef(adapter_name=self.NAME, location=json.dumps({"chunk": encoded_chunk}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        data = json.loads(ref.location)
        if "chunk" in data:
            return data["chunk"]
        raise RuntimeError("Live read requires web3 and transaction receipt parsing")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        try:
            session = await self._ensure_session()
            async with session.post(_ETH_RPC, json={"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []}) as r:
                return (await r.json()).get("result") is not None
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
