"""Sanity document adapter -- stores chunks as Sanity CMS documents (type: picardChunk).

Requires: aiohttp, an API token, project ID, dataset name.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence
from urllib.parse import quote

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "sanity-document"
_API_DOCS_URL  = "https://www.sanity.io/docs/http-api"
_API_VERSION   = "v2024-01-01"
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


class SanityDocumentAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        project_id: str = "",
        dataset: str = "production",
        api_version: str = "2024-01-01",
    ) -> None:
        self._api_token = api_token
        self._project_id = project_id
        self._dataset = dataset
        self._api_version = api_version
        self._reg: dict[str, str] = {}
        self._session = None

    def _base(self) -> str:
        return f"https://{self._project_id}.api.sanity.io/v{self._api_version}/data"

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
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,sanity-api-token", "substrate": "sanity-document"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{self._base()}/mutate/{self._dataset}",
            json={"mutations": [{"createOrReplace": {
                "_type": "picardChunk",
                "_id": f"picard-{token}",
                "picardName": f"picard:{manifest_id}:{token}",
                "picardData": encoded_chunk,
            }}]},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "doc_id": f"picard-{token}",
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        groq = f'*[_id == "{loc["doc_id"]}"][0]{{picardData}}'
        async with session.get(
            f"{self._base()}/query/{self._dataset}",
            params={"query": groq},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("result", {}).get("picardData", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.post(
            f"{self._base()}/mutate/{self._dataset}",
            json={"mutations": [{"delete": {"id": loc["doc_id"]}}]},
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            groq = f'*[_type == "picardChunk" && picardName match "picard:{manifest_id}:*"]{{_id, picardName}}'
            async with session.get(
                f"{self._base()}/query/{self._dataset}",
                params={"query": groq},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for doc in data.get("result", []):
                        name = doc.get("picardName", "")
                        if name.startswith(prefix):
                            tok = name[len(prefix):]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "doc_id": doc["_id"],
                                                          "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "doc_id": f"picard-{token}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token or not self._project_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                f"{self._base()}/query/{self._dataset}",
                params={"query": "*[_type == 'sanity.imageAsset'][0]{_id}"},
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
