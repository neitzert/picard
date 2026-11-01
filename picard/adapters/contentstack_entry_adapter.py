"""Contentstack entry adapter -- stores chunks as Contentstack content type entries.

The content type must have fields: title (string), picard_data (text).
Requires: aiohttp, an API key, authtoken, content type UID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "contentstack-entry"
_BASE = "https://api.contentstack.io/v3"
_API_DOCS_URL  = "https://www.contentstack.com/docs/developers/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:f8fc009351c572b1"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ContentstackEntryAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        authtoken: str = "",
        content_type_uid: str = "",
        environment: str = "development",
    ) -> None:
        self._api_key = api_key
        self._authtoken = authtoken
        self._content_type_uid = content_type_uid
        self._environment = environment
        self._reg: dict[str, str] = {}
        self._session = None

    def _entries_url(self) -> str:
        return f"{_BASE}/content_types/{self._content_type_uid}/entries"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "api_key": self._api_key,
                "authtoken": self._authtoken,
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
            tags={"requires": "aiohttp,contentstack-credentials", "substrate": "contentstack-entry"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(self._entries_url(), json={"entry": {
            "title": f"picard:{manifest_id}:{token}",
            "picard_data": encoded_chunk,
        }}) as resp:
            resp.raise_for_status()
            data = await resp.json()
        entry_uid = data["entry"]["uid"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "uid": entry_uid, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._entries_url()}/{loc['uid']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["entry"]["picard_data"]
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._entries_url()}/{loc['uid']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        import json as _json
        try:
            session = await self._get_session()
            async with session.get(
                self._entries_url(),
                params={"query": _json.dumps({"title": {"$regex": f"^picard:{manifest_id}:"}})},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for entry in data.get("entries", []):
                        title = entry.get("title", "")
                        if title.startswith(prefix):
                            tok = title[len(prefix):]
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "uid": entry["uid"],
                                                          "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "uid": "", "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key or not self._authtoken:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/stacks") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
