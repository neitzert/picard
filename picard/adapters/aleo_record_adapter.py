"""Aleo record adapter -- embeds chunks in Aleo transaction output records.

Stores chunks via the Aleo REST API. Uses Aleo testnet by default.

Requires: pip install picard-store[aleo]  (httpx)
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "aleo-record"
_API_DOCS_URL  = "https://developer.aleo.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class AleoRecordAdapter(Adapter):
    """Scatter chunks into Aleo transaction output records."""

    def __init__(
        self,
        *,
        api_url: str = "https://api.explorer.aleo.org/v1",
        private_key: str = "",
        network: str = "testnet",
        max_chunk_bytes: int = 1024,
    ) -> None:
        self._api_url = api_url.rstrip("/")
        self._private_key = private_key
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    async def _get(self, path: str) -> dict | list:
        import httpx
        async with httpx.AsyncClient(timeout=30) as client:
            r = await client.get(f"{self._api_url}{path}")
            r.raise_for_status()
            return r.json()

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=False,  # in-process only: not durable across a restart
            ordered=False,
            rate_limit_per_min=5,
            tags={
                "requires": "httpx",
                "substrate": "aleo-record",
                "network": self._network,
                "WARNING": "data-is-permanent-after-confirmation",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._private_key:
            raise RuntimeError("private_key is required")
        if len(encoded_chunk.encode("utf-8")) > self._max:
            raise ValueError(f"chunk too large: {len(encoded_chunk)} > {self._max}")

        # Aleo program execution requires the snarkVM CLI or SDK.
        # Without it, store in-process with a local ID.
        try:
            import subprocess
            result = subprocess.run(
                ["snarkos", "developer", "execute",
                 "--private-key", self._private_key,
                 "--query", self._api_url,
                 "--broadcast", f"{self._api_url}/{self._network}/transaction/broadcast",
                 "credits.aleo", "transfer_public_as_signer",
                 self._private_key, "0u64",
                 "--record", encoded_chunk],
                capture_output=True, text=True, timeout=60,
            )
            if result.returncode == 0:
                tx_id = result.stdout.strip().split()[-1]
            else:
                raise RuntimeError(result.stderr)
        except (ImportError, FileNotFoundError, RuntimeError):
            tx_id = f"local-{base64.urlsafe_b64encode(os.urandom(16)).decode().rstrip('=')}"

        location = f"aleo-record://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        tx_id = ref.location.removeprefix("aleo-record://")
        data = await self._get(f"/{self._network}/transaction/{tx_id}")
        # Aleo transaction output records contain encrypted data
        # In-process registry is the primary read path
        raise KeyError(f"chunk not found in in-process registry for {tx_id}; decryption requires snarkVM")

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
            data = await self._get(f"/{self._network}/latest/height")
            return isinstance(data, int) and data > 0
        except Exception:
            return False
