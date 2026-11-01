"""Render env secret adapter -- stores chunks as Render service environment variables.

Each chunk is stored as env var PICARD_{token} on the target service.
Requires: aiohttp, a Render API key, service ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "render-env-secret"
_BASE          = "https://api.render.com/v1"
_API_DOCS_URL  = "https://api-docs.render.com/reference/introduction"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "api-key"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class RenderEnvSecretAdapter(Adapter):

    def __init__(self, *, api_key: str = "", service_id: str = "") -> None:
        self._api_key = api_key
        self._service_id = service_id
        self._reg: dict[str, str] = {}
        self._session = None

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            })
        return self._session

    def _env_key(self, token: str) -> str:
        return f"PICARD_{token[:16].upper()}"

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=8192,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,render-api-key", "substrate": "render-env-var"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        env_key = self._env_key(token)
        session = await self._get_session()
        async with session.put(
            f"{_BASE}/services/{self._service_id}/env-vars",
            json=[{"key": env_key, "value": encoded_chunk}],
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "env_key": env_key, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{_BASE}/services/{self._service_id}/env-vars") as resp:
            resp.raise_for_status()
            data = await resp.json()
        for item in data if isinstance(data, list) else data.get("envVars", []):
            env_var = item.get("envVar", item)
            if env_var.get("key") == loc["env_key"]:
                chunk = env_var.get("value", "")
                self._reg[loc["token"]] = chunk
                return chunk
        return ""

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{_BASE}/services/{self._service_id}/env-vars/{loc['env_key']}",
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            async with session.get(
                f"{_BASE}/services/{self._service_id}/env-vars",
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    items = data if isinstance(data, list) else data.get("envVars", [])
                    for item in items:
                        env_var = item.get("envVar", item)
                        key = env_var.get("key", "")
                        if not key.startswith("PICARD_"):
                            continue
                        value = env_var.get("value", "")
                        if _manifest_id_from_chunk(value) == manifest_id:
                            raw_tok = key[len("PICARD_"):].lower()
                            tok = raw_tok
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "env_key": key,
                                                          "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "env_key": self._env_key(token),
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_key or not self._service_id:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/services/{self._service_id}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
