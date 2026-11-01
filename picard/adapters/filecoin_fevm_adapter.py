"""Filecoin FEVM adapter -- stores chunks in Filecoin EVM calldata.

Filecoin's FEVM (Filecoin EVM) is EVM-compatible.  Defaults to the
Calibration testnet (chain_id=314159).

Requires: pip install picard-store[ethereum]  (httpx, eth-account)
"""

from __future__ import annotations

from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.adapters.ethereum_calldata_adapter import EthereumCalldataAdapter

_NAME          = "filecoin-fevm"
_API_DOCS_URL  = "https://docs.filecoin.io/smart-contracts/fundamentals/filecoin-evm/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class FilecoinFEVMAdapter(EthereumCalldataAdapter):
    """Scatter chunks into Filecoin FEVM transaction calldata."""

    def __init__(
        self,
        *,
        rpc_url: str = "https://api.calibration.node.glif.io/rpc/v1",
        private_key: str = "",
        chain_id: int = 314159,
        max_chunk_bytes: int = 8192,
    ) -> None:
        super().__init__(
            rpc_url=rpc_url,
            private_key=private_key,
            chain_id=chain_id,
            max_chunk_bytes=max_chunk_bytes,
        )

    def profile(self) -> AdapterProfile:
        base = super().profile()
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=base.max_chunk_bytes,
            persistent=base.persistent,
            ordered=base.ordered,
            rate_limit_per_min=base.rate_limit_per_min,
            tags={
                "requires": "httpx,eth-account",
                "substrate": "filecoin-fevm",
                "chain_id": str(self._chain_id),
                "network": "calibration-testnet" if self._chain_id == 314159 else "mainnet",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        ref = await super().write_chunk(encoded_chunk)
        location = ref.location.replace("ethereum-calldata://", "filecoin-fevm://")
        self._registry[location] = self._registry.pop(ref.location, encoded_chunk)
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        normalized_loc = ref.location.replace("filecoin-fevm://", "ethereum-calldata://")
        from picard.adapters.base import StoredChunkRef as SCR
        result = await super().read_chunk(SCR(adapter_name="ethereum-calldata", location=normalized_loc))
        self._registry[ref.location] = result
        return result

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
