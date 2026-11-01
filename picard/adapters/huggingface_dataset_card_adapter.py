"""HuggingFace dataset card adapter -- stores chunks as files in a HF dataset repo.

Each chunk is stored as {manifest_id}-{token}.txt in the dataset repository.
Requires: aiohttp, a HuggingFace API token, repo_id (e.g. "username/picard-store").
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "huggingface-dataset-card"
_HUB = "https://huggingface.co"
_API = "https://huggingface.co/api"
_API_DOCS_URL  = "https://huggingface.co/docs/hub/api"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4b99635a0fcce213"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HuggingfaceDatasetCardAdapter(Adapter):

    def __init__(self, *, api_token: str = "", repo_id: str = "") -> None:
        self._api_token = api_token
        self._repo_id = repo_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=524288,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp,huggingface-api-token", "substrate": "hf-dataset-file"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        filename = f"{manifest_id}-{token}.txt"
        session = await self._get_session()
        async with session.post(
            f"{_API}/datasets/{self._repo_id}/commit/main",
            json={"operations": [{"action": "upsert", "path": filename,
                                   "content": encoded_chunk}],
                  "summary": f"picard write {token}"},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "filename": filename, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{_HUB}/datasets/{self._repo_id}/resolve/main/{loc['filename']}",
        ) as resp:
            resp.raise_for_status()
            chunk = await resp.text()
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.post(
            f"{_API}/datasets/{self._repo_id}/commit/main",
            json={"operations": [{"action": "delete", "path": loc["filename"]}],
                  "summary": f"picard delete {loc['token']}"},
        ) as resp:
            return resp.status in (200, 201, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"{manifest_id}-"
        try:
            session = await self._get_session()
            async with session.get(
                f"{_API}/datasets/{self._repo_id}/tree/main",
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for item in data:
                        path = item.get("path", "")
                        if path.startswith(prefix) and path.endswith(".txt"):
                            tok = path[len(prefix):-4]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "filename": path,
                                                          "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "filename": f"{manifest_id}-{token}.txt",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_API}/whoami-v2") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
