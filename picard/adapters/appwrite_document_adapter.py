"""Appwrite Database document adapter -- stores chunks as collection documents.

Uses the Appwrite REST API to create/read/delete documents in a picard_chunks
collection. Requires an Appwrite project with a collection pre-created with
fields: token (string), chunk (string), manifest_id (string).
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "appwrite-document"
_API_DOCS_URL  = "https://appwrite.io/docs/references/"
_API_VERSION   = "v1"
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


class AppwriteDocumentAdapter(Adapter):

    def __init__(
        self,
        *,
        endpoint: str = "https://cloud.appwrite.io/v1",
        project_id: str = "",
        api_key: str = "",
        database_id: str = "picard",
        collection_id: str = "chunks",
    ) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._project = project_id
        self._api_key = api_key
        self._database = database_id
        self._collection = collection_id

    def _headers(self) -> dict:
        return {
            "X-Appwrite-Project": self._project,
            "X-Appwrite-Key": self._api_key,
            "Content-Type": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            tags={"substrate": "appwrite-db", "edge": "serverless"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        doc_id = uuid.uuid4().hex
        url = f"{self._endpoint}/databases/{self._database}/collections/{self._collection}/documents"
        body = {
            "documentId": doc_id,
            "data": {"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id},
        }
        async with aiohttp.ClientSession() as s:
            async with s.post(url, json=body, headers=self._headers()) as r:
                r.raise_for_status()
        loc = json.dumps({"token": token, "doc_id": doc_id})
        return StoredChunkRef(adapter_name=_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        import aiohttp
        loc = json.loads(ref.location)
        doc_id = loc["doc_id"]
        url = f"{self._endpoint}/databases/{self._database}/collections/{self._collection}/documents/{doc_id}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        return data["chunk"]

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        import aiohttp
        loc = json.loads(ref.location)
        doc_id = loc["doc_id"]
        url = f"{self._endpoint}/databases/{self._database}/collections/{self._collection}/documents/{doc_id}"
        async with aiohttp.ClientSession() as s:
            async with s.delete(url, headers=self._headers()) as r:
                return r.status < 300

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        import aiohttp
        url = f"{self._endpoint}/databases/{self._database}/collections/{self._collection}/documents"
        params = {"queries[]": f'equal("manifest_id", "{manifest_id}")'}
        async with aiohttp.ClientSession() as s:
            async with s.get(url, params=params, headers=self._headers()) as r:
                r.raise_for_status()
                data = await r.json()
        refs = []
        for doc in data.get("documents", []):
            refs.append(StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": doc["token"], "doc_id": doc["$id"]}),
            ))
        return refs

    async def health_check(self) -> bool:
        if not self._project or not self._api_key:
            return False
        try:
            import aiohttp
            url = f"{self._endpoint}/health"
            async with aiohttp.ClientSession() as s:
                async with s.get(url, headers=self._headers()) as r:
                    return r.status < 500
        except Exception:
            return False
