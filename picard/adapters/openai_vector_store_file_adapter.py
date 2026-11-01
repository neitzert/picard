"""OpenAI vector store file adapter -- stores chunks as OpenAI Files.

Each chunk is uploaded as a text file with purpose "assistants".
Optionally attaches to a vector store for retrieval.

Requires: aiohttp, an OpenAI API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "openai-vector-store-file"
_BASE          = "https://api.openai.com/v1"
_API_DOCS_URL  = "https://platform.openai.com/docs/api-reference"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class OpenaiVectorStoreFileAdapter(Adapter):

    def __init__(self, *, api_key: str = "", vector_store_id: str = "") -> None:
        self._api_key = api_key
        self._vector_store_id = vector_store_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_key}",
                "OpenAI-Beta": "assistants=v2",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=524288,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp,openai-api-key", "substrate": "openai-files-api"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        filename = f"picard-{manifest_id}-{token}.txt"
        session = await self._get_session()
        form = aiohttp.FormData()
        form.add_field("purpose", "assistants")
        form.add_field("file", encoded_chunk.encode(), filename=filename, content_type="text/plain")
        async with session.post(f"{_BASE}/files", data=form) as resp:
            resp.raise_for_status()
            data = await resp.json()
        file_id = data["id"]
        if self._vector_store_id:
            async with session.post(
                f"{_BASE}/vector_stores/{self._vector_store_id}/files",
                json={"file_id": file_id},
                headers={"Content-Type": "application/json"},
            ) as resp:
                pass
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "file_id": file_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_BASE}/files/{loc['file_id']}/content") as resp:
            resp.raise_for_status()
            chunk = await resp.text()
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{_BASE}/files/{loc['file_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard-{manifest_id}-"
        try:
            session = await self._get_session()
            after = None
            while True:
                params: dict = {"purpose": "assistants", "limit": "100"}
                if after:
                    params["after"] = after
                async with session.get(f"{_BASE}/files", params=params) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for file in data.get("data", []):
                    fname = file.get("filename", "")
                    if fname.startswith(prefix) and fname.endswith(".txt"):
                        tok = fname[len(prefix):-4]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "file_id": file["id"],
                                                      "manifest": manifest_id}),
                            ))
                if not data.get("has_more"):
                    break
                after = data["last_id"]
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "file_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/models") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
