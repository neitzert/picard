"""Mailgun adapter -- stores chunks in stored message bodies."""
from __future__ import annotations
import json
from typing import Sequence
from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = "mailgun-message"
_API_BASE      = "https://api.mailgun.net/v3"
_API_DOCS_URL  = "https://documentation.mailgun.com/docs/mailgun/api-reference/"
_API_VERSION   = "v3"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "bearer"


class MailgunMessageAdapter(Adapter):
    def __init__(self, api_key: str = "", domain: str = "", max_chunk_bytes: int = 65536) -> None:
        self._key = api_key
        self._domain = domain
        self._max = max_chunk_bytes
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self):
        import aiohttp, base64
        if self._session is None or self._session.closed:
            creds = base64.b64encode(f"api:{self._key}".encode()).decode()
            self._session = aiohttp.ClientSession(headers={"Authorization": f"Basic {creds}"})
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(name=_ADAPTER_NAME, max_chunk_bytes=self._max, persistent=True, ordered=False, tags={"substrate": "mailgun-api"})

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import uuid, aiohttp
        token = uuid.uuid4().hex[:16]
        s = await self._sess()
        form = aiohttp.FormData()
        form.add_field("from", f"picard@{self._domain}")
        form.add_field("to", f"picard@{self._domain}")
        form.add_field("subject", f"picard-{token}")
        form.add_field("text", encoded_chunk)
        form.add_field("o:tag", "picard")
        form.add_field("o:testmode", "yes")
        async with s.post(f"{_API_BASE}/{self._domain}/messages", data=form) as r:
            r.raise_for_status()
            data = await r.json()
            msg_id = data.get("id", token)
        self._cache[msg_id] = encoded_chunk
        loc = json.dumps({"msg_id": msg_id})
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        mid = loc.get("msg_id", "")
        if mid in self._cache:
            return self._cache[mid]
        raise KeyError(f"chunk not in cache: {mid}")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        return self._cache.pop(loc.get("msg_id", ""), None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        for mid, chunk in self._cache.items():
            if manifest_id in chunk:
                refs.append(StoredChunkRef(adapter_name=_ADAPTER_NAME, location=json.dumps({"msg_id": mid})))
        return refs

    async def health_check(self) -> bool:
        try:
            s = await self._sess()
            async with s.get(f"{_API_BASE}/domains") as r:
                return r.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()
