"""Uniswap v3 position URI adapter -- in-process encoding via position description."""

from __future__ import annotations

import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://docs.uniswap.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:ac3399afedae62b4"
_AUTH_TYPE     = "none"


class UniswapPositionUriAdapter(Adapter):
    """In-process adapter: encodes chunks in Uniswap v3 position description field."""

    NAME = "uniswap-position-uri"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=2048,
            persistent=False,
            ordered=True,
            rate_limit_per_min=100,
            tags={"protocol": "uniswap-v3", "field": "position.description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        metadata = {
            "name": "PICARD Position",
            "description": encoded_chunk,
            "image": "data:image/svg+xml;base64,",
        }
        encoded = base64.b64encode(json.dumps(metadata).encode()).decode()
        token_uri = f"data:application/json;base64,{encoded}"
        loc = json.dumps({"token_uri": token_uri})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import base64
        data = json.loads(ref.location)
        token_uri = data["token_uri"]
        _, b64 = token_uri.split(",", 1)
        metadata = json.loads(base64.b64decode(b64).decode())
        return metadata["description"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return []

    async def health_check(self) -> bool:
        return True
