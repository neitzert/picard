"""Funkwhale track adapter -- stores chunks in track descriptions.

Requires: aiohttp, Funkwhale API URL, username, password.
"""

from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "funkwhale-track"
_API_DOCS_URL  = "https://docs.funkwhale.audio/api/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_AUTH_TYPE     = "basic"


def _extract_manifest(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class FunkwhaleTrackAdapter(Adapter):
    """Stores chunks in Funkwhale track description fields."""

    def __init__(self, *, api_url: str = "", username: str = "",
                 password: str = "") -> None:
        self._base = api_url.rstrip("/")
        self._username = username
        self._password = password
        self._session = None
        self._token: str | None = None
        self._reg: dict[str, str] = {}

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession()
        return self._session

    async def _get_token(self) -> str:
        if not self._token:
            session = await self._get_session()
            async with session.post(
                f"{self._base}/api/v1/token/",
                json={"username": self._username, "password": self._password},
            ) as resp:
                resp.raise_for_status()
                self._token = (await resp.json()).get("token", "")
        return self._token

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME, max_chunk_bytes=4096, persistent=True, ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "funkwhale-url,username,password",
                  "substrate": "funkwhale-track"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        manifest_id = _extract_manifest(encoded_chunk)
        token = uuid.uuid4().hex[:16]
        tok = await self._get_token()
        session = await self._get_session()
        import aiohttp
        form = aiohttp.FormData()
        form.add_field("title", f"picard-{token}")
        form.add_field("description", encoded_chunk)
        form.add_field("position", "1")
        form.add_field("tags", f"picard,{manifest_id}")
        async with session.post(
            f"{self._base}/api/v1/uploads/",
            data=form,
            headers={"Authorization": f"JWT {tok}"},
        ) as resp:
            resp.raise_for_status()
            upload_id = (await resp.json()).get("uuid", token)
        self._reg[token] = encoded_chunk
        return StoredChunkRef(adapter_name=_NAME,
                              location=json.dumps({"token": token, "upload_id": upload_id,
                                                    "manifest": manifest_id}))

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        if loc["token"] in self._reg:
            return self._reg[loc["token"]]
        tok = await self._get_token()
        session = await self._get_session()
        async with session.get(
            f"{self._base}/api/v1/uploads/{loc['upload_id']}/",
            headers={"Authorization": f"JWT {tok}"},
        ) as resp:
            resp.raise_for_status()
            chunk = (await resp.json()).get("description", "")
        self._reg[loc["token"]] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            tok = await self._get_token()
            session = await self._get_session()
            async with session.delete(
                f"{self._base}/api/v1/uploads/{loc['upload_id']}/",
                headers={"Authorization": f"JWT {tok}"},
            ) as resp:
                return resp.status in (200, 204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        refs = []
        try:
            tok = await self._get_token()
            session = await self._get_session()
            async with session.get(
                f"{self._base}/api/v1/uploads/",
                params={"tag": manifest_id, "page_size": 50},
                headers={"Authorization": f"JWT {tok}"},
            ) as resp:
                if resp.status != 200:
                    return refs
                items = (await resp.json()).get("results", [])
            for item in items:
                title = item.get("title", "")
                desc = item.get("description", "")
                if title.startswith("picard-") and _extract_manifest(desc) == manifest_id:
                    tok_val = title[len("picard-"):]
                    self._reg[tok_val] = desc
                    refs.append(StoredChunkRef(adapter_name=_NAME,
                        location=json.dumps({"token": tok_val,
                                              "upload_id": item.get("uuid", ""),
                                              "manifest": manifest_id})))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._base:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base}/api/v1/instance/") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
        if self._session is not None:
            await self._session.close()
            self._session = None
