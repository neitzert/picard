"""PocketBase adapter -- stores chunks as records in a PocketBase collection.

Uses the PocketBase REST API.  Each chunk is a record in the
``picard_chunks`` collection (created automatically).

Requires: pip install httpx
Environment: POCKETBASE_URL (default http://localhost:8090),
             POCKETBASE_EMAIL, POCKETBASE_PASSWORD
"""

from __future__ import annotations

import json
import os
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef
from picard.chunker import Chunk

_ADAPTER_NAME = "pocketbase"
_API_DOCS_URL  = "https://pocketbase.io/docs/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:3088a5f8335f2e57"
_AUTH_TYPE     = "basic"


class PocketBaseAdapter(Adapter):
    """Scatter chunks into a PocketBase backend."""

    def __init__(
        self,
        url: str | None = None,
        email: str | None = None,
        password: str | None = None,
        *,
        max_chunk_bytes: int = 500_000_000,
    ) -> None:
        self._url = (url or os.environ.get("POCKETBASE_URL", "http://localhost:8090")).rstrip("/")
        self._email = email or os.environ.get("POCKETBASE_EMAIL", "")
        self._password = password or os.environ.get("POCKETBASE_PASSWORD", "")
        self._max = max_chunk_bytes
        self._session = None
        self._token: str = ""
        self._initialized = False

    async def _get_session(self):
        if self._session is not None:
            return self._session
        import httpx

        self._session = httpx.AsyncClient()
        return self._session

    async def _authenticate(self):
        session = await self._get_session()
        resp = await session.post(
            f"{self._url}/api/admins/auth-with-password",
            json={"identity": self._email, "password": self._password},
        )
        resp.raise_for_status()
        self._token = resp.json()["token"]
        self._session.headers.update({"Authorization": self._token})

    async def _ensure_collection(self):
        if self._initialized:
            return
        if not self._token:
            await self._authenticate()
        session = await self._get_session()
        # Check if collection exists
        resp = await session.get(f"{self._url}/api/collections/picard_chunks")
        if resp.status_code == 404:
            # Create collection
            resp = await session.post(
                f"{self._url}/api/collections",
                json={
                    "name": "picard_chunks",
                    "type": "base",
                    "schema": [
                        {"name": "manifest_id", "type": "text", "required": True},
                        {"name": "block_index", "type": "number", "required": True},
                        {"name": "chunk_index", "type": "number", "required": True},
                        {"name": "chunk_key", "type": "text", "required": True},
                        {"name": "data", "type": "text", "required": True},
                    ],
                },
            )
            resp.raise_for_status()
        self._initialized = True

    @staticmethod
    def _chunk_key(manifest_id: str, block_index: int, chunk_index: int) -> str:
        return f"{manifest_id}:{block_index}:{chunk_index}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=self._max,
            persistent=True,
            ordered=False,
            rate_limit_per_min=2_000,
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        await self._ensure_collection()
        session = await self._get_session()
        chunk = Chunk.decode(encoded_chunk)
        ckey = self._chunk_key(chunk.manifest_id, chunk.block_index, chunk.chunk_index)

        # Check for existing record to update
        resp = await session.get(
            f"{self._url}/api/collections/picard_chunks/records",
            params={"filter": f'chunk_key="{ckey}"', "perPage": 1},
        )
        resp.raise_for_status()
        existing = resp.json().get("items", [])

        payload = {
            "manifest_id": chunk.manifest_id,
            "block_index": chunk.block_index,
            "chunk_index": chunk.chunk_index,
            "chunk_key": ckey,
            "data": encoded_chunk,
        }

        if existing:
            rec_id = existing[0]["id"]
            resp = await session.patch(
                f"{self._url}/api/collections/picard_chunks/records/{rec_id}",
                json=payload,
            )
        else:
            resp = await session.post(
                f"{self._url}/api/collections/picard_chunks/records",
                json=payload,
            )
        resp.raise_for_status()
        rec_id = resp.json()["id"]

        loc = json.dumps({"manifest_id": chunk.manifest_id, "rec_id": rec_id, "chunk_key": ckey})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        await self._ensure_collection()
        session = await self._get_session()
        loc = json.loads(ref.location)
        resp = await session.get(
            f"{self._url}/api/collections/picard_chunks/records/{loc['rec_id']}"
        )
        if resp.status_code == 404:
            raise ValueError(f"chunk not found: {ref.location}")
        resp.raise_for_status()
        return resp.json()["data"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        await self._ensure_collection()
        session = await self._get_session()
        loc = json.loads(ref.location)
        resp = await session.delete(
            f"{self._url}/api/collections/picard_chunks/records/{loc['rec_id']}"
        )
        return resp.status_code in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        await self._ensure_collection()
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            resp = await session.get(
                f"{self._url}/api/collections/picard_chunks/records",
                params={
                    "filter": f'manifest_id="{manifest_id}"',
                    "perPage": 200,
                    "page": page,
                    "fields": "id,manifest_id,chunk_key",
                },
            )
            resp.raise_for_status()
            body = resp.json()
            for item in body.get("items", []):
                refs.append(
                    StoredChunkRef(
                        adapter_name=_ADAPTER_NAME,
                        location=json.dumps(
                            {
                                "manifest_id": manifest_id,
                                "rec_id": item["id"],
                                "chunk_key": item["chunk_key"],
                            }
                        ),
                    )
                )
            if page >= body.get("totalPages", 1):
                break
            page += 1
        return refs

    async def close(self) -> None:
        if self._session is not None:
            await self._session.aclose()
            self._session = None

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            resp = await session.get(f"{self._url}/api/health")
            return resp.status_code == 200
        except Exception:
            return False
