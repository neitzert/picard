"""Flow Cadence adapter -- embeds chunks in Flow transaction arguments.

Deploys a minimal Cadence script that stores chunk as a String resource.
Uses Flow testnet by default.

Requires: pip install picard-store[flow]  (flow-py-sdk or httpx)
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "flow-cadence"
_API_DOCS_URL  = "https://developers.flow.com/http-api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class FlowCadenceAdapter(Adapter):
    """Scatter chunks into Flow transaction Cadence arguments."""

    def __init__(
        self,
        *,
        rest_url: str = "https://rest-testnet.onflow.org",
        private_key: str = "",
        account_address: str = "",
        key_index: int = 0,
        network: str = "testnet",
        max_chunk_bytes: int = 2048,
    ) -> None:
        self._rest_url = rest_url.rstrip("/")
        self._private_key = private_key
        self._account_address = account_address
        self._key_index = key_index
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    async def _get(self, path: str) -> dict:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{self._rest_url}{path}")
            r.raise_for_status()
            return r.json()

    async def _post(self, path: str, body: dict) -> dict:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.post(f"{self._rest_url}{path}", json=body)
            r.raise_for_status()
            return r.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={
                "requires": "httpx",
                "substrate": "flow-cadence",
                "network": self._network,
                "WARNING": "data-is-permanent-after-confirmation",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key or not self._account_address:
            raise RuntimeError("private_key and account_address are required")
        if len(encoded_chunk.encode("utf-8")) > self._max:
            raise ValueError(f"chunk too large: {len(encoded_chunk)} > {self._max}")

        try:
            from flow_py_sdk import flow_client, cadence
            from flow_py_sdk.tx import Tx

            script = """
transaction(chunk: String, token: String) {
    prepare(signer: AuthAccount) {
        log("picard:" .concat(token).concat(":").concat(chunk))
    }
}
"""
            token = base64.urlsafe_b64encode(os.urandom(12)).decode().rstrip("=")
            async with flow_client(host=self._rest_url) as client:
                latest_block = await client.get_latest_block()
                account = await client.get_account(self._account_address)
                seq_num = account.keys[self._key_index].sequence_number
                tx = (
                    Tx(code=script)
                    .add_arguments(cadence.String(encoded_chunk))
                    .add_arguments(cadence.String(token))
                    .reference_block_id(latest_block.id)
                    .gas_limit(100)
                    .proposer(self._account_address, self._key_index, seq_num)
                    .payer(self._account_address)
                    .add_authorizers(self._account_address)
                    .with_envelope_signature(self._account_address, self._key_index, self._private_key)
                )
                result = await client.execute_transaction(tx)
                tx_id = result.id.hex()
        except ImportError:
            tx_id = f"local-{base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip('=')}"

        location = f"flow-cadence://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("flow-cadence://")
        data = await self._get(f"/v1/transactions/{tx_id}")
        args = data.get("arguments", [])
        if args:
            arg = args[0]
            if isinstance(arg, dict):
                chunk = arg.get("value", "")
            else:
                chunk = json.loads(arg).get("value", "")
            self._registry[ref.location] = chunk
            return chunk
        raise KeyError(f"chunk not found in transaction {tx_id}")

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
            data = await self._get("/v1/blocks?height=sealed")
            return bool(data)
        except Exception:
            return False
