"""TON transaction body adapter -- stores chunks in TON transaction body cells.

Sends a TON transfer to self with the chunk encoded as a text comment
cell body.  TON cell body supports up to 127 bytes per cell (UTF-8).

Requires: pip install picard-store[ton]  (tonsdk or pytoniq-core)
"""

from __future__ import annotations

import asyncio
import json
import time
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "ton-body"
_TESTNET_ENDPOINT = "https://testnet.toncenter.com/api/v2"
_MAINNET_ENDPOINT = "https://toncenter.com/api/v2"
_API_DOCS_URL     = "https://toncenter.com/api/v2/"
_API_VERSION      = "v2"
_LAST_VERIFIED    = "2026-11-01"
_AUTH_TYPE        = "api-key"


class TONBodyAdapter(Adapter):
    """Scatter chunks into TON transaction body comment fields."""

    def __init__(
        self,
        *,
        mnemonics: list[str] | str = "",
        endpoint: str = "",
        api_key: str = "",
        network: str = "testnet",
        max_chunk_bytes: int = 127,
    ) -> None:
        if isinstance(mnemonics, str):
            self._mnemonics = mnemonics.split() if mnemonics else []
        else:
            self._mnemonics = list(mnemonics)
        from picard.netsafe import require_http_url
        self._endpoint = require_http_url(
            endpoint or (
                _TESTNET_ENDPOINT if network == "testnet" else _MAINNET_ENDPOINT
            ),
            "TON endpoint",
        )
        self._api_key = api_key
        self._network = network
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={
                "requires": "tonsdk",
                "substrate": "ton-body",
                "network": self._network,
            },
        )

    def _headers(self) -> dict:
        if self._api_key:
            return {"X-API-Key": self._api_key}
        return {}

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        if not self._mnemonics:
            raise RuntimeError("mnemonics is required")
        body_bytes = encoded_chunk.encode("utf-8")
        if len(body_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(body_bytes)} > {self._max}")

        def _send():
            try:
                from tonsdk.contract.wallet import Wallets, WalletVersionEnum
                from tonsdk.utils import to_nano, bytes_to_b64str
                from tonsdk.crypto import mnemonic_to_wallet_key
            except ImportError:
                raise ImportError("tonsdk required: pip install tonsdk")
            import urllib.request

            pub_key, priv_key = mnemonic_to_wallet_key(self._mnemonics)
            _mnemonics, pub_k, priv_k, wallet = Wallets.from_mnemonics(
                self._mnemonics, WalletVersionEnum.v3r2, 0
            )
            address = wallet.address.to_string(True, True, False)

            seqno_url = f"{self._endpoint}/getWalletInformation?address={address}"
            with urllib.request.urlopen(seqno_url, timeout=10) as r:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
                seqno_data = json.loads(r.read())
            seqno = seqno_data.get("result", {}).get("seqno", 0)

            query = wallet.create_transfer_message(
                to_addr=address,
                amount=to_nano(0, "ton"),
                seqno=seqno,
                payload=encoded_chunk,
            )
            boc = bytes_to_b64str(query["message"].to_boc(False))

            send_url = f"{self._endpoint}/sendBoc"
            req = urllib.request.Request(
                send_url,
                data=json.dumps({"boc": boc}).encode(),
                headers={"Content-Type": "application/json", **self._headers()},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=15) as r:  # nosemgrep: python.lang.security.audit.dynamic-urllib-use-detected.dynamic-urllib-use-detected
                result = json.loads(r.read())
            return result.get("result", {}).get("@extra", str(int(time.time())))

        tx_id = await asyncio.to_thread(_send)
        location = f"ton-body://{tx_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raise KeyError(f"chunk not in registry: {ref.location}")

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
            import httpx
            url = f"{self._endpoint}/getMasterchainInfo"
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(url, headers=self._headers())
                return r.status_code == 200
        except Exception:
            return False
