"""Replicate prediction metadata adapter -- stores chunks in Replicate prediction inputs.

EXPERIMENTAL: each write creates a Replicate prediction that intentionally fails
quickly, storing chunk data in the input payload. Each write costs API credits.
persistent=False because predictions expire; completed predictions persist but
delete_chunk is a cancel-only operation.

Requires: aiohttp, a Replicate API token, a cheap model version hash.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "replicate-prediction-meta"
_BASE          = "https://api.replicate.com/v1"
_API_DOCS_URL  = "https://replicate.com/docs/reference/http"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:4bfb97bbc0fc60f4"
_AUTH_TYPE     = "bearer"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ReplicatePredictionMetaAdapter(Adapter):

    def __init__(self, *, api_token: str = "", model_version: str = "") -> None:
        self._api_token = api_token
        self._model_version = model_version
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Token {self._api_token}",
                "Content-Type": "application/json",
            })
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=False,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,replicate-api-token", "substrate": "replicate-prediction-input",
                  "experimental": "true", "cost_warning": "true",
                  "note": "costs-api-credits-per-write"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/predictions",
            json={"version": self._model_version,
                  "input": {"picard_name": f"picard:{manifest_id}:{token}",
                             "picard_data": encoded_chunk, "prompt": "x"}},
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        prediction_id = data["id"]
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "prediction_id": prediction_id,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_BASE}/predictions/{loc['prediction_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("input", {}).get("picard_data", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/predictions/{loc['prediction_id']}/cancel",
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        prefix = f"picard:{manifest_id}:"
        try:
            session = await self._get_session()
            cursor = None
            while True:
                params: dict = {"limit": "100"}
                if cursor:
                    params["cursor"] = cursor
                async with session.get(f"{_BASE}/predictions", params=params) as resp:
                    if resp.status != 200:
                        break
                    data = await resp.json()
                for pred in data.get("results", []):
                    pname = pred.get("input", {}).get("picard_name", "")
                    if pname.startswith(prefix):
                        tok = pname[len(prefix):]
                        if tok not in seen:
                            seen.add(tok)
                            refs.append(StoredChunkRef(
                                adapter_name=_NAME,
                                location=json.dumps({"token": tok, "prediction_id": pred["id"],
                                                      "manifest": manifest_id}),
                            ))
                cursor = data.get("next")
                if not cursor:
                    break
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "prediction_id": "",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/account") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
