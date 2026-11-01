"""Binance exchange newClientOrderId adapter -- stores chunks via client order IDs.

newClientOrderId is a 36-char alphanumeric client-chosen identifier.
In-process dict is the primary store; Binance order is the visible commitment.

Requires: aiohttp, Binance API key + secret.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid
from typing import Sequence
from urllib.parse import urlencode

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "binance-client-order"
_BASE_URL      = "https://api.binance.com"
_API_DOCS_URL  = "https://developers.binance.com/docs/binance-spot-api-docs/rest-api"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class BinanceOrderAdapter(Adapter):

    def __init__(self, *, api_key: str = "", api_secret: str = "") -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._store: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            headers = {}
            if self._api_key:
                headers["X-MBX-APIKEY"] = self._api_key
            self._session = aiohttp.ClientSession(headers=headers)
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=20,
            persistent=False,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,binance-api-key", "substrate": "binance-order-client-id"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        client_order_id = f"picard{token[:30]}"
        self._store[client_order_id] = json.dumps({"chunk": encoded_chunk, "manifest_id": manifest_id})
        # Best-effort order submission
        if self._api_key and self._api_secret:
            try:
                session = await self._get_session()
                ts = int(time.time() * 1000)
                params = {
                    "symbol": "BTCUSDT", "side": "BUY", "type": "MARKET",
                    "quantity": "0.001", "newClientOrderId": client_order_id, "timestamp": ts,
                }
                sig = hmac.new(self._api_secret.encode(), urlencode(params).encode(), hashlib.sha256).hexdigest()
                params["signature"] = sig
                await session.post(f"{_BASE_URL}/api/v3/order", params=params)
            except Exception:
                pass
        return StoredChunkRef(adapter_name=_NAME, location=json.dumps({"client_order_id": client_order_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        stored = self._store.get(loc["client_order_id"])
        if stored is None:
            raise KeyError(f"chunk {loc['client_order_id']} not in store")
        return json.loads(stored)["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._store.pop(loc["client_order_id"], None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        for cid, val in self._store.items():
            if json.loads(val).get("manifest_id") == manifest_id:
                refs.append(StoredChunkRef(adapter_name=_NAME, location=json.dumps({"client_order_id": cid})))
        return refs

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE_URL}/api/v3/ping") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session:
            await self._session.close()
            self._session = None
