"""New Relic custom event adapter -- stores chunks as Insights custom events.

Uses the New Relic Event Insert API. Each chunk becomes a PicardChunk event
with token, chunk, and manifestId attributes.

Requires: aiohttp, New Relic account_id, insert key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "newrelic-event"
_EVENT_TYPE = "PicardChunk"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class NewrelicEventAdapter(Adapter):

    def __init__(
        self,
        *,
        account_id: str = "",
        insert_key: str = "",
        query_key: str = "",
        region: str = "US",
    ) -> None:
        self._account_id = account_id
        self._insert_key = insert_key
        self._query_key = query_key
        self._region = region.upper()
        self._reg: dict[str, str] = {}
        self._session = None

    def _insert_url(self) -> str:
        if self._region == "EU":
            return f"https://insights-collector.eu01.nr-data.net/v1/accounts/{self._account_id}/events"
        return f"https://insights-collector.newrelic.com/v1/accounts/{self._account_id}/events"

    def _query_url(self) -> str:
        if self._region == "EU":
            return f"https://insights-api.eu01.nr-data.net/v1/accounts/{self._account_id}/query"
        return f"https://insights-api.newrelic.com/v1/accounts/{self._account_id}/query"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=300,
            tags={"requires": "aiohttp,newrelic-insert-key", "substrate": "newrelic-custom-event"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            self._insert_url(),
            headers={
                "X-Insert-Key": self._insert_key,
                "Content-Type": "application/json",
            },
            json=[{
                "eventType": _EVENT_TYPE,
                "token": token,
                "chunk": encoded_chunk,
                "manifestId": manifest_id,
            }],
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        nrql = f"SELECT chunk FROM {_EVENT_TYPE} WHERE token = '{loc['token']}' SINCE 30 days ago LIMIT 1"
        async with session.get(
            self._query_url(),
            headers={"X-Query-Key": self._query_key, "Accept": "application/json"},
            params={"nrql": nrql},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        results = data.get("results", [{}])
        chunk = results[0].get("events", [{}])[0].get("chunk", "") if results else ""
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            nrql = (
                f"SELECT token FROM {_EVENT_TYPE} WHERE manifestId = '{manifest_id}' "
                f"SINCE 30 days ago LIMIT 1000"
            )
            async with session.get(
                self._query_url(),
                headers={"X-Query-Key": self._query_key, "Accept": "application/json"},
                params={"nrql": nrql},
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for evt in data.get("results", [{}])[0].get("events", []):
                        tok = evt.get("token", "")
                        if tok and tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "manifest": manifest_id}),
                            ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._account_id or not self._insert_key:
            return False
        try:
            session = await self._get_session()
            async with session.post(
                self._insert_url(),
                headers={"X-Insert-Key": self._insert_key, "Content-Type": "application/json"},
                json=[{"eventType": "PicardHealthCheck", "test": "1"}],
            ) as resp:
                return resp.status in (200, 202)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
