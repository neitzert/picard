"""Palm NFT sidechain adapter -- stores chunks in transaction calldata.



Palm is an Ethereum sidechain focused on NFTs, using PALM token for gas.

Chain ID: 11297108109. Requires Infura key for RPC access.

"""



from __future__ import annotations



import json

import os

from typing import Sequence



from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef


_API_DOCS_URL  = "https://github.com/neitzert/picard"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:a3832d795d4ac366"
_AUTH_TYPE     = "none"





def _default_rpc() -> str:

    infura_key = os.getenv("INFURA_KEY", "")

    if infura_key:

        return f"https://palm-mainnet.infura.io/v3/{infura_key}"

    return "https://palm-mainnet.public.blastapi.io"





class PalmCalldataAdapter(Adapter):

    """Scatter chunks into Palm NFT sidechain transaction calldata."""



    NAME = "palm-calldata"

    CHAIN_ID = 11297108109



    def __init__(self, private_key: str = "", rpc_url: str = "") -> None:

        self._private_key = private_key

        self._rpc_url = rpc_url or _default_rpc()

        self._session = None



    async def _ensure_session(self):

        if self._session is None:

            import aiohttp

            self._session = aiohttp.ClientSession()

        return self._session



    async def _rpc(self, method: str, params: list) -> dict:

        session = await self._ensure_session()

        async with session.post(self._rpc_url, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}) as r:

            return await r.json()



    def profile(self) -> AdapterProfile:

        return AdapterProfile(

            name=self.NAME,

            max_chunk_bytes=32_768,

            persistent=True,

            ordered=False,

            rate_limit_per_min=20,

            tags={"chain": "palm", "chain_id": str(self.CHAIN_ID)},

        )



    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:

        from eth_account import Account





        acct = Account.from_key(self._private_key)

        nonce = int((await self._rpc("eth_getTransactionCount", [acct.address, "pending"])).get("result", "0x0"), 16)

        gas_price = int((await self._rpc("eth_gasPrice", [])).get("result", "0x3b9aca00"), 16)

        calldata = "0x" + encoded_chunk.encode().hex()

        tx = {

            "chainId": self.CHAIN_ID,

            "nonce": nonce,

            "gasPrice": gas_price,

            "gas": 50_000 + len(encoded_chunk) * 68,

            "to": acct.address,

            "value": 0,

            "data": calldata,

        }

        signed = acct.sign_transaction(tx)

        result = await self._rpc("eth_sendRawTransaction", ["0x" + signed.raw_transaction.hex()])

        tx_hash = result.get("result", "")

        if not tx_hash:

            raise RuntimeError(f"eth_sendRawTransaction failed: {result}")

        return StoredChunkRef(adapter_name=self.NAME, location=f"{self.NAME}://{tx_hash}")



    async def read_chunk(self, ref: StoredChunkRef) -> str:

        tx_hash = ref.location.split("://", 1)[-1]

        result = await self._rpc("eth_getTransactionByHash", [tx_hash])

        tx = result.get("result")

        if not tx:

            raise ValueError(f"transaction not found: {tx_hash}")

        input_data = tx.get("input", "0x")

        if input_data == "0x" or len(input_data) <= 2:

            raise ValueError(f"no calldata in tx {tx_hash}")

        return bytes.fromhex(input_data[2:]).decode()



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

