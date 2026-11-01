"""Strapi entry adapter -- stores chunks as Strapi content type entries.

The content type must have fields: picard_name (string), picard_data (text).
Strapi is open source and self-hostable.

Requires: aiohttp, an API token, base URL, content type UID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "strapi-entry"

_API_DOCS_URL  = "https://docs.strapi.io/dev-docs/api/rest"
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


class StrapiEntryAdapter(Adapter):

    def __init__(
        self,
        *,
        base_url: str = "",
        api_token: str = "",
        content_type: str = "picard-chunks",
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._api_token = api_token
        self._content_type = content_type
        self._reg: dict[str, str] = {}
        self._session = None

    def _url(self) -> str:
        return f"{self._base_url}/api/{self._content_type}"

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
            tags={"requires": "aiohttp,strapi-api-token", "substrate": "strapi-content-entry",
                  "self-hostable": "true"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._url(), json={"data": {
            "picard_name": f"picard:{manifest_id}:{token}",
            "picard_data": encoded_chunk,
        }}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        entry_id = data["data"]["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "entry_id": entry_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._url()}/{loc['entry_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["data"]["attributes"]["picard_data"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._url()}/{loc['entry_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            page = 1
            while True:
                async with session.get(
                    self._url(),
                    params={
                        "filters[picard_name][$startsWith]": prefix,
                        "pagination[page]": str(page),
                        "pagination[pageSize]": "100",
                        "fields[0]": "picard_name",
                    },
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                entries = data.get("data", [])
                if not entries:
                    break
                for entry in entries:
                    name = entry.get("attributes", {}).get("picard_name", "")
                    if name.startswith(prefix):
                        tok = name[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "entry_id": entry["id"],
                                                      "manifest": manifest_id}),
                            ))
                total_pages = data.get("meta", {}).get("pagination", {}).get("pageCount", 1)
                if page >= total_pages:
                    break
                page += 1
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "entry_id": 0, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._base_url or not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/_health") as resp:
                return resp.status in (200, 204)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
