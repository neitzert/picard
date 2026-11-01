"""Smartsheet row adapter -- stores chunks as rows in a Smartsheet sheet.

Requires: aiohttp, a Smartsheet API token, sheet ID, name column ID, data column ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "smartsheet-row"
_BASE = "https://api.smartsheet.com/2.0"
_API_DOCS_URL  = "https://smartsheet.redoc.ly/"
_API_VERSION   = "2.0"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f4f84c93b0340b2d"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class SmartsheetRowAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        sheet_id: str = "",
        name_column_id: str = "",
        data_column_id: str = "",
    ) -> None:
        self._api_token = api_token
        self._sheet_id = sheet_id
        self._name_column_id = name_column_id
        self._data_column_id = data_column_id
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
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=60,
            tags={"requires": "aiohttp,smartsheet-api-token", "substrate": "smartsheet-row"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/sheets/{self._sheet_id}/rows",
            json=[{"cells": [
                {"columnId": self._name_column_id, "value": f"picard:{manifest_id}:{token}"},
                {"columnId": self._data_column_id, "value": encoded_chunk},
            ]}],
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        row_id = str(data["result"][0]["id"])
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
            f"{_BASE}/sheets/{self._sheet_id}/rows/{loc['row_id']}",
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = ""
        for cell in data.get("cells", []):
            if str(cell.get("columnId", "")) == str(self._data_column_id):
                chunk = cell.get("value", "")
                break
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{_BASE}/sheets/{self._sheet_id}/rows",
            params={"rowIds": loc["row_id"]},
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            async with session.get(
                f"{_BASE}/search/sheets/{self._sheet_id}",
                params={"query": f"picard:{manifest_id}"},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for result in data.get("results", []):
                        text = result.get("text", "")
                        if text.startswith(prefix):
                            tok = text[len(prefix):]
                            row_id = str(result.get("objectId", ""))
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "row_id": row_id,
                                                          "manifest": manifest_id}),
                                ))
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
            async with session.get(f"{_BASE}/users/me") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
