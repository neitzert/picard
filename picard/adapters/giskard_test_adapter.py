"""Giskard test artifact adapter -- stores chunks as Giskard project artifacts.

Giskard is an open-source ML model testing platform. Requires a self-hosted
Giskard server. The project must have a dataset-type artifact type available.

Requires: aiohttp, an API key, base URL, project key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME          = "giskard-test"
_API_DOCS_URL  = "https://docs.giskard.ai/en/stable/"
_API_VERSION   = "v2"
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


class GiskardTestAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        base_url: str = "http://localhost:19000",
        project_key: str = "",
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._project_key = project_key
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            })
        return self._session

    def _artifacts_url(self) -> str:
        return f"{self._base_url}/api/v2/projects/{self._project_key}/artifacts"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,giskard-api-key", "substrate": "giskard-artifact",
                  "self-hostable": "true", "note": "giskard-rest-api-may-vary-by-version"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            self._artifacts_url(),
            json={"picard_name": f"picard:{manifest_id}:{token}",
                  "picard_data": encoded_chunk, "type": "dataset"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        artifact_id = data.get("id", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "artifact_id": artifact_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._artifacts_url()}/{loc['artifact_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("picard_data", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._artifacts_url()}/{loc['artifact_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            async with session.get(
                self._artifacts_url(),
                params={"type": "dataset"},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for artifact in data if isinstance(data, list) else data.get("items", []):
                        name = artifact.get("picard_name", "")
                        if name.startswith(prefix):
                            tok = name[len(prefix):]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok,
                                                          "artifact_id": artifact.get("id", tok),
                                                          "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "artifact_id": token,
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._base_url:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/api/v2/meta/info") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
