"""Honeycomb event adapter -- stores chunks as Honeycomb dataset events.

Each chunk is sent as a structured event with token, chunk, and manifest_id fields.
Read-back uses the Honeycomb Query API to fetch events by token.

Requires: aiohttp, Honeycomb API key, dataset name.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "honeycomb-event"
_BASE = "https://api.honeycomb.io"
_API_DOCS_URL  = "https://docs.honeycomb.io/api/"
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


class HoneycombEventAdapter(Adapter):

    def __init__(
        self,
        *,
        api_key: str = "",
        dataset: str = "picard-chunks",
    ) -> None:
        self._api_key = api_key
        self._dataset = dataset
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "X-Honeycomb-Team": self._api_key,
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=65536,
            persistent=True,
            ordered=False,
            rate_limit_per_min=300,
            tags={"requires": "aiohttp,honeycomb-api-key", "substrate": "honeycomb-event"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/1/events/{self._dataset}",
            json={"token": token, "chunk": encoded_chunk, "manifest_id": manifest_id},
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
        query = {
            "calculations": [{"op": "HEATMAP", "column": "chunk"}],
            "filters": [{"column": "token", "op": "=", "value": loc["token"]}],
            "limit": 1,
            "time_range": 2592000,
        }
        async with session.post(
            f"{_BASE}/1/queries/{self._dataset}",
            json=query,
        ) as resp:
            resp.raise_for_status()
            qdata = await resp.json()
        query_id = qdata.get("id", "")
        if not query_id:
            return self._reg.get(loc["token"], "")
        async with session.get(
            f"{_BASE}/1/query_results/{self._dataset}/{query_id}",
        ) as resp2:
            resp2.raise_for_status()
            result = await resp2.json()
        events = result.get("results", [{}])[0].get("data", {}).get("events", [])
        if events:
            chunk = events[0].get("data", {}).get("chunk", "")
            self._reg[loc["token"]] = chunk
            return chunk
        return self._reg.get(loc["token"], "")

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        return True

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs: list[StoredChunkRef] = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            query = {
                "calculations": [{"op": "COUNT"}],
                "breakdowns": ["token"],
                "filters": [{"column": "manifest_id", "op": "=", "value": manifest_id}],
                "limit": 1000,
                "time_range": 2592000,
            }
            async with session.post(
                f"{_BASE}/1/queries/{self._dataset}",
                json=query,
            ) as resp:
                if resp.status == 200:
                    qdata = await resp.json()
                    query_id = qdata.get("id", "")
                    if query_id:
                        async with session.get(
                            f"{_BASE}/1/query_results/{self._dataset}/{query_id}",
                        ) as resp2:
                            if resp2.status == 200:
                                result = await resp2.json()
                                for row in result.get("results", []):
                                    tok = row.get("data", {}).get("token", "")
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
        if not self._api_key:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/1/auth") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
