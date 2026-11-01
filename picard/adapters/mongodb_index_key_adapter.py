"""MongoDB index-key adapter -- stores chunks as values of an indexed field.

Each chunk is stored in the 'k' field of a document in picard.idx, with a
compound index on (k, manifest). The indexed field is the substrate.

Requires: pip install motor
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "mongodb-index-key"
_COLL          = "idx"
_API_DOCS_URL  = "https://www.mongodb.com/docs/manual/indexes/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:dc67b2ce54781cdb"
_AUTH_TYPE     = "basic"


def _manifest_id(chunk: str) -> str:
    try:
        parts = chunk.split(":")
        return parts[2] if parts[0] == "PCHK" and len(parts) >= 3 else ""
    except Exception:
        return ""


class MongodbIndexKeyAdapter(Adapter):

    def __init__(self, *, url: str = "mongodb://127.0.0.1:27017",
                 dbname: str = "picard") -> None:
        self._url = url
        self._dbname = dbname
        self._client = None
        self._coll = None
        self._indexed = False
        self._reg: dict[str, str] = {}

    async def _get_coll(self):
        if self._coll is None:
            from motor.motor_asyncio import AsyncIOMotorClient
            self._client = AsyncIOMotorClient(self._url)
            self._coll = self._client[self._dbname][_COLL]
        if not self._indexed:
            await self._coll.create_index([("k", 1), ("manifest", 1)])
            self._indexed = True
        return self._coll

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"requires": "motor", "substrate": "mongodb-indexed-field"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        mid = _manifest_id(encoded_chunk)
        coll = await self._get_coll()
        await coll.insert_one({"_id": token, "k": encoded_chunk, "manifest": mid})
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        token = json.loads(ref.location)["token"]
        if token in self._reg:
            return self._reg[token]
        coll = await self._get_coll()
        doc = await coll.find_one({"_id": token})
        if doc is None:
            raise KeyError(f"mongodb-index-key chunk not found: {token}")
        chunk = doc["k"]
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        token = json.loads(ref.location)["token"]
        self._reg.pop(token, None)
        coll = await self._get_coll()
        await coll.delete_one({"_id": token})
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        coll = await self._get_coll()
        refs = []
        async for doc in coll.find({"manifest": manifest_id}):
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": doc["_id"]}),
            ))
        return refs

    async def health_check(self) -> bool:
        try:
            coll = await self._get_coll()
            await coll.database.client.admin.command("ping")
            return True
        except Exception:
            return False

    async def close(self) -> None:
        if self._client is not None:
            self._client.close()
            self._client = None
            self._coll = None
