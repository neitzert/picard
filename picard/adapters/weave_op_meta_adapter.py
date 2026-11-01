"""Weave op metadata adapter -- stores chunks as W&B Weave call inputs.

Each chunk is stored as the input of a Weave call (trace) in a W&B project.
Requires: aiohttp, a W&B API key, entity name, project name.
"""
from __future__ import annotations

import base64
import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "weave-op-meta"
_BASE = "https://trace.wandb.ai"
_API_DOCS_URL  = "https://weave-docs.wandb.ai/"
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


class WeaveOpMetaAdapter(Adapter):

    def __init__(self, *, api_key: str = "", entity: str = "", project: str = "") -> None:
        self._api_key = api_key
        self._entity = entity
        self._project = project
        self._reg: dict[str, str] = {}
        self._session = None

    def _project_id(self) -> str:
        return f"{self._entity}/{self._project}"

    def _auth_header(self) -> str:
        creds = base64.b64encode(f"user:{self._api_key}".encode()).decode()
        return f"Basic {creds}"

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": self._auth_header(),
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=131072,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,wandb-api-key", "substrate": "weave-call-input"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import time
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        now = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        trace_id = f"picard-{manifest_id}"
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/calls/start",
            json={"project_id": self._project_id(), "start": {
                "call_id": token,
                "trace_id": trace_id,
                "op_name": f"picard:{manifest_id}:{token}",
                "inputs": {"data": encoded_chunk},
                "started_at": now,
            }},
        ) as resp:
            resp.raise_for_status()
        async with session.post(
            f"{_BASE}/calls/{token}/finish",
            json={"project_id": self._project_id(),
                  "end": {"call_id": token, "ended_at": now, "outputs": {}, "summary": {}}},
        ) as resp:
            pass
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "trace_id": trace_id, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        import aiohttp
        async with session.post(
            f"{_BASE}/calls/query_stream",
            json={"project_id": self._project_id(),
                  "filter": {"call_ids": [loc["token"]]}, "limit": 1},
        ) as resp:
            resp.raise_for_status()
            text = await resp.text()
        for line in text.splitlines():
            if line.strip():
                try:
                    data = json.loads(line)
                    chunk = data.get("inputs", {}).get("data", "")
                    self._reg[loc["token"]] = chunk
                    return chunk
                except Exception:
                    pass
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/calls/delete",
            json={"project_id": self._project_id(), "call_ids": [loc["token"]]},
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        trace_id = f"picard-{manifest_id}"
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            async with session.post(
                f"{_BASE}/calls/query_stream",
                json={"project_id": self._project_id(),
                      "filter": {"trace_ids": [trace_id]}, "limit": 1000},
            ) as resp:
                if resp.status == 200:
                    text = await resp.text()
                    for line in text.splitlines():
                        if not line.strip():
                            continue
                        try:
                            call = json.loads(line)
                            op = call.get("op_name", "")
                            if op.startswith(prefix):
                                tok = op[len(prefix):]
                                if tok not in seen:
                                    seen.add(tok)
                                    refs.append(StoredChunkRef(
                                        adapter_name=_NAME,
                                        location=json.dumps({"token": tok, "trace_id": trace_id,
                                                              "manifest": manifest_id}),
                                    ))
                        except Exception:
                            pass
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "trace_id": trace_id,
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key or not self._entity:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/health") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
