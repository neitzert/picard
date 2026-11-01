"""ERC-721 tokenURI metadata adapter -- in-process data URI encoding."""

from __future__ import annotations

import base64
import json
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_API_DOCS_URL  = "https://eips.ethereum.org/EIPS/eip-721"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8423d5805c59214d"
_AUTH_TYPE     = "none"


class Erc721TokenUriAdapter(Adapter):
    """In-process adapter: encodes chunks as ERC-721 tokenURI data URI metadata."""

    NAME = "erc721-token-uri"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=self.NAME,
            max_chunk_bytes=32_768,
            persistent=False,
            ordered=True,
            rate_limit_per_min=10000,
            tags={"protocol": "erc721", "field": "tokenURI.description"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        metadata = {"name": "PICARD", "description": encoded_chunk, "image": ""}
        b64 = base64.b64encode(json.dumps(metadata).encode()).decode()
        token_uri = f"data:application/json;base64,{b64}"
        loc = json.dumps({"token_uri": token_uri})
        return StoredChunkRef(adapter_name=self.NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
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
