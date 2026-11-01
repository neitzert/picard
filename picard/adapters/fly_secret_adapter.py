"""Fly.io secret adapter -- stores chunks as Fly app secrets.

Fly secrets are write-only by design; values are not readable via API after
creation. This adapter is persistent=False because cold reads are impossible.
Reads only work from the in-session _reg cache.

Requires: aiohttp, a Fly API token, app name.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "fly-secret"
_BASE          = "https://api.machines.dev/v1"
_API_DOCS_URL  = "https://fly.io/docs/machines/api/"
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


class FlySecretAdapter(Adapter):

    def __init__(self, *, api_token: str = "", app_name: str = "") -> None:
        self._api_token = api_token
        self._app_name = app_name
        self._reg: dict[str, str] = {}
        self._session = None

    def _key(self, token: str) -> str:
        return f"PICARD_{token[:16].upper()}"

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
            max_chunk_bytes=4096,
            persistent=False,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp,fly-api-token", "substrate": "fly-app-secret",
                  "note": "write-only-api-cold-reads-impossible"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        key = self._key(token)
        session = await self._get_session()
        async with session.post(
            f"{_BASE}/apps/{self._app_name}/secrets",
            json={"secrets": {key: encoded_chunk}},
        ) as resp:
            resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "key": key, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        raise RuntimeError(
            "fly-secret: Fly secrets are write-only; cold reads are not supported. "
            "Value is only accessible in the session that wrote it."
        )

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        session = await self._get_session()
        async with session.delete(
            f"{_BASE}/apps/{self._app_name}/secrets/{loc['key']}",
        ) as resp:
            return resp.status in (200, 204)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        seen: set[str] = set()
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/apps/{self._app_name}/secrets") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    for secret in data if isinstance(data, list) else []:
                        name = secret.get("name", "")
                        if name.startswith("PICARD_"):
                            tok = name[len("PICARD_"):].lower()
                            if tok in self._reg:
                                chunk = self._reg[tok]
                                if _manifest_id_from_chunk(chunk) == manifest_id and tok not in seen:
                                    seen.add(tok)
                                    refs.append(StoredChunkRef(
                                        adapter_name=_NAME,
                                        location=json.dumps({"token": tok, "key": name,
                                                              "manifest": manifest_id}),
                                    ))
        except Exception:
            pass
        for token, chunk in self._reg.items():
            if _manifest_id_from_chunk(chunk) == manifest_id and token not in seen:
                seen.add(token)
                refs.append(StoredChunkRef(
                    adapter_name=_NAME,
                    location=json.dumps({"token": token, "key": self._key(token),
                                          "manifest": manifest_id}),
                ))
        return refs

    async def health_check(self) -> bool:
        if not self._api_token or not self._app_name:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{_BASE}/apps/{self._app_name}") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
