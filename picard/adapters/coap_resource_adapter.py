"""CoAP resource adapter -- stores chunks as CoAP resource values via PUT.

Requires: pip install aiocoap
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "coap-resource"
_API_DOCS_URL  = "https://www.rfc-editor.org/rfc/rfc7252"
_API_VERSION   = "rfc-7252"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

try:
    import aiocoap as _aiocoap
except ImportError:
    raise ImportError("coap-resource adapter requires aiocoap: pip install aiocoap")


class CoapResourceAdapter(Adapter):
    """Scatter chunks into CoAP resource PUT payloads."""

    def __init__(
        self,
        base_uri: str = "coap://localhost",
        *,
        resource_prefix: str = "/picard",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._base_uri = base_uri.rstrip("/")
        self._resource_prefix = resource_prefix
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={"substrate": "iot", "protocol": "coap"},
        )

    def _uri(self, chunk_id: str) -> str:
        return f"{self._base_uri}{self._resource_prefix}/{chunk_id}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex
        uri = self._uri(chunk_id)
        context = await _aiocoap.Context.create_client_context()
        try:
            request = _aiocoap.Message(
                code=_aiocoap.PUT,
                uri=uri,
                payload=encoded_chunk.encode("utf-8"),
            )
            await context.request(request).response
        finally:
            await context.shutdown()
        loc = json.dumps({"uri": uri, "chunk_id": chunk_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        loc = json.loads(ref.location)
        context = await _aiocoap.Context.create_client_context()
        try:
            request = _aiocoap.Message(code=_aiocoap.GET, uri=loc["uri"])
            resp = await context.request(request).response
            return resp.payload.decode("utf-8")
        finally:
            await context.shutdown()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        self._cache.pop(ref.location, None)
        try:
            loc = json.loads(ref.location)
            context = await _aiocoap.Context.create_client_context()
            try:
                request = _aiocoap.Message(code=_aiocoap.DELETE, uri=loc["uri"])
                await context.request(request).response
            finally:
                await context.shutdown()
            return True
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            context = await _aiocoap.Context.create_client_context()
            try:
                request = _aiocoap.Message(
                    code=_aiocoap.GET,
                    uri=f"{self._base_uri}/.well-known/core",
                )
                await context.request(request).response
                return True
            finally:
                await context.shutdown()
        except Exception:
            return False
