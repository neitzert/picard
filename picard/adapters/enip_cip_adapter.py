"""EtherNet/IP CIP adapter -- stores chunks in EtherNet/IP string tag attributes.

Uses the cpppo library to write to string tags on an EtherNet/IP CIP device
(or simulator).

Requires: pip install picard-store[enip]  (cpppo)
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "enip-cip"
_MAX_BYTES     = 82
_API_DOCS_URL  = "https://www.odva.org/technology-standards/key-technologies/ethernet-ip"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


class EnipCipAdapter(Adapter):
    """Scatter chunks into EtherNet/IP CIP string tag attributes."""

    def __init__(
        self,
        *,
        host: str = "localhost",
        port: int = 44818,
        max_chunk_bytes: int = _MAX_BYTES,
    ) -> None:
        self._host = host
        self._port = port
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "cpppo", "substrate": "enip-cip", "protocol": "EtherNet/IP"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        try:
            import cpppo  # noqa: F401
        except ImportError:
            raise ImportError("cpppo required: pip install cpppo")

        data = encoded_chunk.encode("utf-8")
        if len(data) > self._max:
            raise ValueError(f"chunk too large: {len(data)} > {self._max}")

        token = uuid.uuid4().hex
        tag_name = f"PICARD_{token[:16]}"
        location = f"enip://{self._host}:{self._port}/{tag_name}"

        def _write():
            from cpppo.server.enip import client
            with client.connector(host=self._host, port=self._port) as conn:
                operations = client.parse_operations(
                    [f"{tag_name}=(SSTRING){encoded_chunk!r}"]
                )
                for _op, _data in conn.operate(operations):
                    pass

        await asyncio.to_thread(_write)
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]

        try:
            import cpppo  # noqa: F401
        except ImportError:
            raise ImportError("cpppo required: pip install cpppo")

        parts = ref.location.split("/")
        tag_name = parts[-1]

        def _read():
            from cpppo.server.enip import client
            results = []
            with client.connector(host=self._host, port=self._port) as conn:
                operations = client.parse_operations([f"{tag_name}"])
                for _op, data in conn.operate(operations):
                    if data:
                        results.append(str(data))
            return results[0] if results else ""

        return await asyncio.to_thread(_read)

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return bool(self._registry.pop(ref.location, None) is not None)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        from picard.chunker import Chunk
        out = []
        for loc, data in self._registry.items():
            try:
                if Chunk.decode(data).manifest_id == manifest_id:
                    out.append(StoredChunkRef(adapter_name=_NAME, location=loc))
            except Exception:
                continue
        return out

    async def health_check(self) -> bool:
        try:
            import cpppo  # noqa: F401
            return True
        except ImportError:
            return False
