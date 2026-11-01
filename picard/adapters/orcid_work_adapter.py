"""ORCID work adapter -- stores chunks in work short-description (sandbox)."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "orcid-work"
_API_BASE = "https://api.sandbox.orcid.org/v3.0"
_API_DOCS_URL  = "https://info.orcid.org/documentation/api-tutorials/"
_API_VERSION   = "v3.0"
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


class OrcidWorkAdapter(Adapter):
    """Stores chunks in ORCID work short-description via ORCID sandbox API."""

    def __init__(self, *, token: str = "", orcid_id: str = "",
                 base_url: str = _API_BASE) -> None:
        self._token = token or os.getenv("ORCID_TOKEN", "")
        self._orcid_id = orcid_id or os.getenv("ORCID_ID", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h = {"Accept": "application/json",
             "Content-Type": "application/json"}
        if self._token:
            h["Authorization"] = f"Bearer {self._token}"
        return h

    async def _get_session(self):
        if self._session is None:
            import aiohttp
            self._session = aiohttp.ClientSession(headers=self._headers())
        return self._session

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=32768,
            persistent=True,
            ordered=False,
            rate_limit_per_min=20,
            tags={"requires": "aiohttp", "substrate": "orcid"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "put-code": None,
            "created-date": None,
            "last-modified-date": None,
            "source": None,
            "title": {
                "title": {"value": f"picard:{token}"},
                "subtitle": None,
                "translated-title": None,
            },
            "short-description": encoded_chunk,
            "type": "OTHER",
            "publication-date": None,
            "visibility": "private",
        }
        url = f"{self._base_url}/{self._orcid_id}/work"
        async with session.post(url, json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        put_code = str(data.get("put-code", token))
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "put_code": put_code,
                                 "orcid_id": self._orcid_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        orcid_id = loc.get("orcid_id", self._orcid_id)
        async with session.get(
                f"{self._base_url}/{orcid_id}/work/{loc['put_code']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data.get("short-description", "")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            orcid_id = loc.get("orcid_id", self._orcid_id)
            async with session.delete(
                    f"{self._base_url}/{orcid_id}/work/{loc['put_code']}") as resp:
                return resp.status in (204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        async with session.get(
                f"{self._base_url}/{self._orcid_id}/works") as resp:
            resp.raise_for_status()
            body = await resp.json()
        for group in body.get("group", []):
            for summary in group.get("work-summary", []):
                title = (summary.get("title", {}) or {})
                title_val = (title.get("title", {}) or {}).get("value", "")
                if not title_val.startswith("picard:"):
                    continue
                token = title_val[len("picard:"):]
                put_code = str(summary.get("put-code", ""))
                chunk = self._reg.get(token, "")
                if not chunk:
                    try:
                        async with session.get(
                                f"{self._base_url}/{self._orcid_id}/work/{put_code}") as r:
                            r.raise_for_status()
                            d = await r.json()
                        chunk = d.get("short-description", "")
                    except Exception:
                        continue
                if _manifest_id_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                             "put_code": put_code,
                                             "orcid_id": self._orcid_id,
                                             "manifest": manifest_id}),
                    ))
        return refs

    async def health_check(self) -> bool:
        if not (self._token and self._orcid_id):
            return False
        try:
            session = await self._get_session()
            async with session.get(
                    f"{self._base_url}/{self._orcid_id}/record") as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
