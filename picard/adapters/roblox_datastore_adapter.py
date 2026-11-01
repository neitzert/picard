"""Roblox DataStore adapter -- stores chunks in Roblox OrderedDataStore entries.

Uses the Roblox Open Cloud DataStore API (v1). Each chunk is written as a
DataStore entry keyed by "picard:<manifest_id>:<token>".

Requires: aiohttp, Roblox Open Cloud API key, universe ID, datastore name.
"""

from __future__ import annotations

import json
import urllib.parse
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "roblox-datastore"
_BASE          = "https://apis.roblox.com/datastores/v1/universes"
_API_DOCS_URL  = "https://create.roblox.com/docs/reference/cloud"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:529e97076b22c652"
_AUTH_TYPE     = "api-key"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class RobloxDatastoreAdapter(Adapter):
    """Stores chunks in Roblox Open Cloud DataStore entries."""

    def __init__(self, *, api_key: str = "", universe_id: str = "",
                 datastore_name: str = "PicardStorage") -> None:
        self._api_key = api_key
        self._universe_id = universe_id
        self._ds_name = datastore_name
        self._session = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(
                headers={"x-api-key": self._api_key,
                         "Content-Type": "application/json"}
            )
        return self._session

    def _url(self, path: str) -> str:
        return f"{_BASE}/{self._universe_id}/standard-datastores/datastore{path}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=4000000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "roblox-api-key,universe-id",
                  "substrate": "roblox-datastore"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        entry_key = f"picard:{manifest_id}:{token}"
        session = await self._get_session()
        async with session.post(
            self._url("/entries/entry"),
            params={"datastoreName": self._ds_name,
                    "entryKey": entry_key},
            data=json.dumps(encoded_chunk),
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "entry_key": entry_key,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(
            self._url("/entries/entry"),
            params={"datastoreName": self._ds_name,
                    "entryKey": loc["entry_key"]},
        ) as resp:
            resp.raise_for_status()
            text = await resp.text()
        try:
            chunk = json.loads(text)
        except Exception:
            chunk = text
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                self._url("/entries/entry"),
                params={"datastoreName": self._ds_name,
                        "entryKey": loc["entry_key"]},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        session = await self._get_session()
        cursor = None
        try:
            while True:
                params: dict = {"datastoreName": self._ds_name,
                                "prefix": prefix,
                                "limit": "100"}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(
                    self._url("/entries"),
                    params=params,
                ) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for entry in data.get("keys", []):
                    key = entry.get("key", "")
                    if key.startswith(prefix) and key not in seen:
                        tok = key[len(prefix):]
                        seen.add(key)
                        refs.append(StoredChunkRef(
                            adapter_name=_NAME,
                            location=json.dumps({"token": tok,
                                                  "entry_key": key,
                                                  "manifest": manifest_id}),
                        ))
                cursor = data.get("nextPageCursor")
                if not cursor:
                    break
        except Exception:
            pass
        for tok, chunk in self._reg.items():
            key = f"picard:{manifest_id}:{tok}"
            if _extract_manifest(chunk) == manifest_id and key not in seen:
                seen.add(key)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": tok,
                                          "entry_key": key,
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key or not self._universe_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(
                f"{_BASE}/{self._universe_id}/standard-datastores",
                params={"limit": "1"},
            ) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
