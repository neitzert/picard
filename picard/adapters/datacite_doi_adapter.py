"""DataCite DOI adapter -- stores chunks in DOI description metadata."""
from __future__ import annotations

import base64
import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "datacite-doi"
_API_BASE = "https://api.test.datacite.org"
_API_DOCS_URL  = "https://support.datacite.org/docs/api"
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


class DataciteDoiAdapter(Adapter):
    """Stores chunks in DataCite DOI description metadata (test endpoint)."""

    def __init__(self, *, client_id: str = "", password: str = "",
                 base_url: str = _API_BASE, prefix: str = "10.82433") -> None:
        self._client_id = client_id or os.getenv("DATACITE_CLIENT_ID", "")
        self._password = password or os.getenv("DATACITE_PASSWORD", "")
        self._base_url = base_url.rstrip("/")
        self._prefix = prefix
        self._session = None
        self._reg: dict[str, str] = {}

    def _auth_header(self) -> str:
        creds = f"{self._client_id}:{self._password}"
        return "Basic " + base64.b64encode(creds.encode()).decode()

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/vnd.api+json"}
        if self._client_id and self._password:
            h["Authorization"] = self._auth_header()
        return h

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp", "substrate": "datacite"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        doi = f"{self._prefix}/picard-{token}"
        session = await self._get_session()
        payload = {
            "data": {
                "type": "dois",
                "attributes": {
                    "doi": doi,
                    "titles": [{"title": f"picard:{token}"}],
                    "descriptions": [{"description": encoded_chunk,
                                      "descriptionType": "Abstract"}],
                    "types": {"resourceTypeGeneral": "Dataset"},
                    "schemaVersion": "http://datacite.org/schema/kernel-4",
                }
            }
        }
        async with session.post(f"{self._base_url}/dois",
                                json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        doi_id = data["data"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "doi_id": doi_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        async with session.get(
                f"{self._base_url}/dois/{loc['doi_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        descs = data["data"]["attributes"].get("descriptions", [])
        chunk = descs[0]["description"] if descs else ""
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{self._base_url}/dois/{loc['doi_id']}") as resp:
                return resp.status in (204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        url = f"{self._base_url}/dois"
        params: dict = {"page[size]": 100,
                        "query": f"prefix:{self._prefix}"}
        while url:
            async with session.get(url, params=params) as resp:
                resp.raise_for_status()
                body = await resp.json()
            for item in body.get("data", []):
                attrs = item.get("attributes", {})
                titles = attrs.get("titles", [])
                title = titles[0]["title"] if titles else ""
                if not title.startswith("picard:"):
                    continue
                token = title[len("picard:"):]
                doi_id = item["id"]
                chunk = self._reg.get(token, "")
                if not chunk:
                    descs = attrs.get("descriptions", [])
                    chunk = descs[0]["description"] if descs else ""
                if _manifest_id_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                             "doi_id": doi_id,
                                             "manifest": manifest_id}),
                    ))
            links = body.get("links", {})
            next_url = links.get("next")
            url = next_url if next_url else None
            params = {}
        return refs

    async def health_check(self) -> bool:
        if not (self._client_id and self._password):
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/heartbeat") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
