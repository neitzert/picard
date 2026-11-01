"""Coda row adapter -- stores chunks as rows in a Coda table.

Requires: aiohttp, a Coda API token, doc ID, table ID.
The table must have columns named "Name" and "Data".
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "coda-row"
_BASE = "https://coda.io/apis/v1"
_API_DOCS_URL  = "https://coda.io/developers/apis/v1"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CodaRowAdapter(Adapter):

    def __init__(self, *, api_token: str = "", doc_id: str = "", table_id: str = "") -> None:
        self._api_token = api_token
        self._doc_id = doc_id
        self._table_id = table_id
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

    def _rows_url(self) -> str:
        return f"{_BASE}/docs/{self._doc_id}/tables/{self._table_id}/rows"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,coda-api-token", "substrate": "coda-table-row"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._rows_url(), json={"rows": [{"cells": [
            {"column": "Name", "value": f"picard:{manifest_id}:{token}"},
            {"column": "Data", "value": encoded_chunk},
        ]}]}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        row_id = data["addedRowIds"][0]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "row_id": row_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            f"{self._rows_url()}/{loc['row_id']}", params={"useColumnNames": "true"},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("values", {}).get("Data", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._rows_url()}/{loc['row_id']}") as resp:
            return resp.status in (200, 202, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            page_token = None
            while True:
                params: dict = {
                    "query": f"picard:{manifest_id}",
                    "useColumnNames": "true",
                    "limit": "100",
                }
                if page_token:
                    params["pageToken"] = page_token
                async with session.get(self._rows_url(), params=params) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for row in data.get("items", []):
                    name_val = row.get("values", {}).get("Name", "")
                    if name_val.startswith(prefix):
                        tok = name_val[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "row_id": row["id"],
                                                      "manifest": manifest_id}),
                            ))
                page_token = data.get("nextPageToken")
                if not page_token:
                    break
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "row_id": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/whoami") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
