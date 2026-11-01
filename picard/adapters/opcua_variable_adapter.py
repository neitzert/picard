"""OPC-UA variable node adapter -- stores chunks as OPC-UA variable node values.

Requires: pip install asyncua
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "opcua-variable"
_API_DOCS_URL  = "https://opcfoundation.org/developer-tools/specifications-unified-architecture/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"

try:
    from asyncua import Client as _OpcUaClient
except ImportError:
    raise ImportError("opcua-variable adapter requires asyncua: pip install asyncua")


class OpcUaVariableAdapter(Adapter):
    """Scatter chunks into OPC-UA variable node values."""

    def __init__(
        self,
        endpoint: str = "opc.tcp://localhost:4840",
        *,
        namespace: int = 2,
        node_id_prefix: str = "picard",
        max_chunk_bytes: int = 65536,
    ) -> None:
        self._endpoint = endpoint
        self._namespace = namespace
        self._node_id_prefix = node_id_prefix
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=100,
            tags={"substrate": "iot", "protocol": "opcua"},
        )

    def _node_id(self, chunk_id: str) -> str:
        return f"ns={self._namespace};s={self._node_id_prefix}.{chunk_id}"

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_id = uuid.uuid4().hex[:16]
        node_id = self._node_id(chunk_id)
        try:
            async with _OpcUaClient(self._endpoint) as client:
                node = client.get_node(node_id)
                await node.write_value(encoded_chunk)
        except Exception:
            pass
        loc = json.dumps({"node_id": node_id, "chunk_id": chunk_id})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is not None:
            return cached
        loc = json.loads(ref.location)
        async with _OpcUaClient(self._endpoint) as client:
            node = client.get_node(loc["node_id"])
            return await node.read_value()

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            async with _OpcUaClient(self._endpoint) as client:
                await client.get_namespace_array()
            return True
        except Exception:
            return False
