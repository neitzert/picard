"""Avro Schema Registry adapter -- stores chunks in Confluent Schema Registry schema docs.

Registers Avro schemas where each schema's `doc` field carries the chunk.
The Schema Registry REST API is Confluent-compatible (also works with
Apicurio, AWS Glue Schema Registry with compatibility settings).

Requires: pip install picard-store[avro]  (httpx)
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "avro-schema-registry"
_API_DOCS_URL  = "https://avro.apache.org/docs/current/specification/"
_API_VERSION   = "1.11"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:8b8b8644ced8fc0e"
_AUTH_TYPE     = "none"


def _make_schema(chunk_id: str, encoded_chunk: str) -> dict:
    return {
        "type": "record",
        "name": f"PicardChunk_{chunk_id}",
        "namespace": "io.picard",
        "doc": encoded_chunk,
        "fields": [
            {"name": "id", "type": "string", "doc": chunk_id}
        ],
    }


class AvroSchemaRegistryAdapter(Adapter):
    """Scatter chunks into Confluent-compatible Avro Schema Registry doc fields."""

    def __init__(
        self,
        *,
        schema_registry_url: str = "http://localhost:8081",
        api_key: str = "",
        api_secret: str = "",
        subject_prefix: str = "picard-chunk",
        max_chunk_bytes: int = 8192,
    ) -> None:
        self._url = schema_registry_url.rstrip("/")
        self._api_key = api_key
        self._api_secret = api_secret
        self._subject_prefix = subject_prefix
        self._max = max_chunk_bytes
        self._registry: dict[str, str] = {}

    def _auth(self):
        if self._api_key and self._api_secret:
            return (self._api_key, self._api_secret)
        return None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={
                "requires": "httpx",
                "substrate": "avro-schema-registry",
            },
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        chunk_bytes = encoded_chunk.encode("utf-8")
        if len(chunk_bytes) > self._max:
            raise ValueError(f"chunk too large: {len(chunk_bytes)} > {self._max}")
        try:
            import httpx
        except ImportError:
            raise ImportError("httpx required")
        chunk_id = uuid.uuid4().hex[:16]
        subject = f"{self._subject_prefix}-{chunk_id}"
        schema = _make_schema(chunk_id, encoded_chunk)
        payload = {"schema": json.dumps(schema)}
        async with httpx.AsyncClient(timeout=15) as client:
            kwargs: dict = {}
            if self._auth():
                kwargs["auth"] = self._auth()
            r = await client.post(
                f"{self._url}/subjects/{subject}/versions",
                json=payload,
                headers={"Content-Type": "application/vnd.schemaregistry.v1+json"},
                **kwargs,
            )
            r.raise_for_status()
            schema_id = r.json().get("id", chunk_id)
        location = f"avro-schema-registry://{subject}@{schema_id}"
        self._registry[location] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME, location=location)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        if ref.location in self._registry:
            return self._registry[ref.location]
        raw = ref.location.removeprefix("avro-schema-registry://")
        subject, schema_id = raw.split("@", 1)
        try:
            import httpx
        except ImportError:
            raise ImportError("httpx required")
        async with httpx.AsyncClient(timeout=15) as client:
            kwargs: dict = {}
            if self._auth():
                kwargs["auth"] = self._auth()
            r = await client.get(
                f"{self._url}/subjects/{subject}/versions/latest",
                **kwargs,
            )
            r.raise_for_status()
            schema_str = r.json().get("schema", "{}")
        schema = json.loads(schema_str)
        chunk = schema.get("doc", "")
        self._registry[ref.location] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        if ref.location not in self._registry:
            return False
        raw = ref.location.removeprefix("avro-schema-registry://")
        subject = raw.split("@")[0]
        try:
            import httpx
            async with httpx.AsyncClient(timeout=15) as client:
                kwargs: dict = {}
                if self._auth():
                    kwargs["auth"] = self._auth()
                await client.delete(f"{self._url}/subjects/{subject}", **kwargs)
        except Exception:
            pass
        del self._registry[ref.location]
        return True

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
            async with httpx.AsyncClient(timeout=5) as client:
                kwargs: dict = {}
                if self._auth():
                    kwargs["auth"] = self._auth()
                r = await client.get(f"{self._url}/", **kwargs)
                return r.status_code in (200, 404)
        except Exception:
            return False
