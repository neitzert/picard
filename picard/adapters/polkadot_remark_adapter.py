"""Polkadot system.remark adapter -- stores chunks in Substrate extrinsics.

Uses the system.remark extrinsic which stores arbitrary bytes on-chain
permanently.  Works on any Substrate-based chain.

Requires: pip install picard-store[substrate]  (substrate-interface)
"""

from __future__ import annotations

import asyncio
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "polkadot-remark"
_API_DOCS_URL  = "https://docs.polkadot.network/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class PolkadotRemarkAdapter(Adapter):
    """Scatter chunks into Substrate system.remark extrinsics."""

    def __init__(
        self,
        *,
        ws_url: str = "wss://westend-rpc.polkadot.io",
        mnemonic_or_seed: str = "",
        ss58_format: int = 42,
        max_chunk_bytes: int = 512,
    ) -> None:
        self._ws_url = ws_url
        self._mnemonic_or_seed = mnemonic_or_seed
        self._ss58_format = ss58_format
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def _substrate(self):
        try:
            from substrateinterface import SubstrateInterface, Keypair
        except ImportError:
            raise ImportError(
                "substrate-interface required: pip install substrate-interface"
            )
        return SubstrateInterface(url=self._ws_url, ss58_format=self._ss58_format)

    def _keypair(self):
        try:
            from substrateinterface import Keypair
        except ImportError:
            raise ImportError("substrate-interface required")
        if self._mnemonic_or_seed.startswith("0x") or len(self._mnemonic_or_seed) == 64:
            return Keypair.create_from_seed(self._mnemonic_or_seed)
        return Keypair.create_from_mnemonic(self._mnemonic_or_seed)

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=6,
            tags={
                "requires": "substrate-interface",
                "substrate": "polkadot-remark",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._mnemonic_or_seed:
            raise RuntimeError("mnemonic_or_seed is required")
        remark_bytes = encoded_chunk.encode("utf-8")
        if len(remark_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(remark_bytes)} > {self._max}")

        def _send():
            substrate = self._substrate()
            keypair = self._keypair()
            call = substrate.compose_call(
                call_module="System",
                call_function="remark",
                call_params={"remark": "0x" + remark_bytes.hex()},
            )
            extrinsic = substrate.create_signed_extrinsic(call=call, keypair=keypair)
            receipt = substrate.submit_extrinsic(extrinsic, wait_for_inclusion=True)
            return receipt.extrinsic_hash

        ex_hash = await asyncio.to_thread(_send)
        location = f"polkadot-remark://{ex_hash}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        ex_hash = ref.location.removeprefix("polkadot-remark://")

        def _fetch():
            substrate = self._substrate()
            result = substrate.retrieve_extrinsic_by_hash(ex_hash)
            if result:
                call_args = result.get("call", {}).get("call_args", [])
                for arg in call_args:
                    if arg.get("name") == "remark":
                        raw = arg.get("value", "")
                        if isinstance(raw, str) and raw.startswith("0x"):
                            return bytes.fromhex(raw[2:]).decode("utf-8")
            raise KeyError(f"remark not found in extrinsic {ex_hash}")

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
                substrate = self._substrate()
                substrate.get_block_hash()
                return True
            except Exception:
                return False
        return await asyncio.to_thread(_check)
