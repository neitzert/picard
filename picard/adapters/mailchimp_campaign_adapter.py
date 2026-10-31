from __future__ import annotations

import json
from typing import Sequence

import aiohttp

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_ADAPTER_NAME = 'mailchimp-campaign'
_API_BASE = 'https://us1.api.mailchimp.com/3.0'


class MailchimpCampaignAdapter(Adapter):

    def __init__(
        self,
        api_key: str = "",
        list_id: str = "",
    ) -> None:
        self._key = api_key
        self._dc = api_key.split('-')[-1] if '-' in api_key else 'us1'
        self._list = list_id
        self._cache: dict[str, str] = {}
        self._session = None

    async def _sess(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
            self._session = None

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_ADAPTER_NAME,
            max_chunk_bytes=100000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "email"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import base64
        sess = await self._sess()
        creds = base64.b64encode(f"anystring:{self._key}".encode()).decode()
        hdrs = {"Authorization": f"Basic {creds}", "Content-Type": "application/json"}
        async with sess.post(
            f"https://{self._dc}.api.mailchimp.com/3.0/campaigns",
            headers=hdrs,
            json={"type": "regular", "settings": {"subject_line": "pchk", "title": "pchk", "from_name": "PICARD", "reply_to": "picard@example.com"}, "recipients": {"list_id": self._list}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
            cid = data.get("id", "")
        async with sess.put(
            f"https://{self._dc}.api.mailchimp.com/3.0/campaigns/{cid}/content",
            headers=hdrs,
            json={"plain_text": encoded_chunk},
        ) as resp2:
            resp2.raise_for_status()
        loc = json.dumps({"id": cid})
        self._cache[loc] = encoded_chunk
        return StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        cached = self._cache.get(ref.location)
        if cached is None:
            raise KeyError(f"chunk not in cache: {ref.location}")
        return cached

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        return self._cache.pop(ref.location, None) is not None

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return [
            StoredChunkRef(adapter_name=_ADAPTER_NAME, location=loc)
            for loc, data in self._cache.items()
            if manifest_id in data
        ]

    async def health_check(self) -> bool:
        try:
            import base64
            sess = await self._sess()
            creds = base64.b64encode(f"anystring:{self._key}".encode()).decode()
            async with sess.get(f"https://{self._dc}.api.mailchimp.com/3.0/ping", headers={"Authorization": f"Basic {creds}"}) as r:
                return r.status == 200
        except Exception:
            return False

    async def capacity(self) -> dict[str, int | None]:
        used = sum(len(v.encode()) for v in self._cache.values())
        return {"used_bytes": used, "free_bytes": None, "total_bytes": None, "chunk_count": len(self._cache)}
