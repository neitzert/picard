"""Vercel env var adapter -- stores chunks as Vercel project environment variables.

Uses type "plain" (not "encrypted") so values are readable via API.
Targets development environment only to avoid deployment side effects.

Requires: aiohttp, a Vercel API token, project ID.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "vercel-env-var"
_BASE = "https://api.vercel.com"
_API_DOCS_URL  = "https://vercel.com/docs/rest-api"
_API_VERSION   = "v9"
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


class VercelEnvVarAdapter(Adapter):

    def __init__(self, *, api_token: str = "", project_id: str = "") -> None:
        self._api_token = api_token
        self._project_id = project_id
        self._reg: dict[str, str] = {}
        self._session = None

    def _env_url(self) -> str:
        return f"{_BASE}/v10/projects/{self._project_id}/env"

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
            rate_limit_per_min=30,
            tags={"requires": "aiohttp,vercel-api-token", "substrate": "vercel-env-var"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        env_key = f"PICARD_{token.upper()}"
        session = await self._get_session()
        async with session.post(self._env_url(), json={
            "key": env_key,
            "value": encoded_chunk,
            "type": "plain",
            "target": ["development"],
        }) as resp:
            resp.raise_for_status()
            data = await resp.json()
        env_id = data.get("id", "") if isinstance(data, dict) else data[0].get("id", "")
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "env_id": env_id, "env_key": env_key,
                                  "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        session = await self._get_session()
        async with session.get(f"{self._env_url()}/{loc['env_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("value", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(f"{self._env_url()}/{loc['env_id']}") as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            async with session.get(self._env_url()) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    envs = data.get("envs", data) if isinstance(data, dict) else data
                    for env in envs if isinstance(envs, list) else []:
                        key = env.get("key", "")
                        if not key.startswith("PICARD_"):
                            continue
                        tok = key[len("PICARD_"):].lower()
                        value = env.get("value", "")
                        if (value and _manifest_id_from_chunk(value) == manifest_id) or (
                            not value and tok in self._reg and
                            _manifest_id_from_chunk(self._reg[tok]) == manifest_id
                        ):
                            if tok not in seen:
                                seen.add(tok)
                                refs.append(StoredChunkRef(
                                    adapter_name=_NAME,
                                    location=json.dumps({"token": tok, "env_id": env.get("id", ""),
                                                          "env_key": key, "manifest": manifest_id}),
                                ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "env_id": "", "env_key": f"PICARD_{token.upper()}",
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/v2/user") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
