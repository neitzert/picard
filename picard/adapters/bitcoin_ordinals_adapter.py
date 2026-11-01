"""Bitcoin Ordinals adapter -- stores chunks as Ordinals inscriptions.

Uses the `ord` CLI to inscribe arbitrary data as Ordinal inscriptions.
Inscriptions are permanent and immutable once confirmed.

WARNING: Inscriptions on mainnet are PERMANENT and PUBLIC.
Use signet or testnet4 for development.

Requires: ord CLI binary in PATH and a funded Bitcoin wallet.
"""

from __future__ import annotations

import asyncio
import json
import os
import tempfile
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "bitcoin-ordinals"
_API_DOCS_URL  = "https://developer.bitcoin.org/reference/rpc/"
_API_VERSION   = "v26"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


class BitcoinOrdinalsAdapter(Adapter):
    """Scatter chunks as Bitcoin Ordinals inscriptions via the ord CLI."""

    def __init__(
        self,
        *,
        bitcoin_rpc_url: str = "http://127.0.0.1:38332",
        ord_data_dir: str = "",
        network: str = "signet",
        fee_rate: int = 1,
        ord_binary: str = "ord",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._bitcoin_rpc_url = bitcoin_rpc_url
        self._ord_data_dir = ord_data_dir
        self._network = network
        self._fee_rate = fee_rate
        self._ord_binary = ord_binary
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=2,
            tags={
                "requires": "ord-cli,bitcoin-node",
                "substrate": "bitcoin-ordinals",
                "network": self._network,
                "WARNING": "inscriptions-are-permanent",
            },
        )

    def _ord_args(self) -> list[str]:
        args = [self._ord_binary]
        if self._network == "signet":
            args += ["--signet"]
        elif self._network == "testnet":
            args += ["--testnet"]
        elif self._network == "testnet4":
            args += ["--testnet4"]
        if self._ord_data_dir:
            args += ["--data-dir", self._ord_data_dir]
        if self._bitcoin_rpc_url:
            args += ["--bitcoin-rpc-url", self._bitcoin_rpc_url]
        return args

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")

        with tempfile.NamedTemporaryFile(
            suffix=".txt", delete=False, mode="wb"
        ) as f:
            f.write(chunk_bytes)
            tmpfile = f.name

        try:
            args = self._ord_args() + [
                "wallet", "inscribe",
                "--fee-rate", str(self._fee_rate),
                "--file", tmpfile,
                "--dry-run" if os.environ.get("PICARD_ORD_DRY_RUN") else "",
            ]
            args = [a for a in args if a]

            proc = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()
            if proc.returncode != 0:
                raise RuntimeError(
                    f"ord inscribe failed (code {proc.returncode}): {stderr.decode()}"
                )
            result = json.loads(stdout.decode())
            inscription_id = result.get("inscriptions", [{}])[0].get("id", "")
            if not inscription_id:
                raise RuntimeError(f"no inscription ID in ord output: {result}")
        finally:
            try:
                os.unlink(tmpfile)
            except OSError:
                pass

        location = f"bitcoin-ordinals://{inscription_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        inscription_id = ref.location.removeprefix("bitcoin-ordinals://")

        args = self._ord_args() + ["inscription", inscription_id, "--json"]
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(
                f"ord inscription lookup failed: {stderr.decode()}"
            )
        data = json.loads(stdout.decode())
        content = data.get("content", "")
        if isinstance(content, bytes):
            content = content.decode("utf-8")
        self._registry[ref.location] = content
        return content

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
            args = self._ord_args() + ["--version"]
            proc = await asyncio.create_subprocess_exec(
                *args,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            await proc.communicate()
            return proc.returncode == 0
        except Exception:
            return False
