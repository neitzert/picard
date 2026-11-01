"""Zenodo record adapter -- stores chunks in Zenodo deposition description."""
from __future__ import annotations

import json
import os
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "zenodo-record"
_API_BASE = "https://zenodo.org/api"
_API_DOCS_URL  = "https://developers.zenodo.org/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:6f55400784416ed7"
_AUTH_TYPE     = "none"


def _manifest_id_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class ZenodoRecordAdapter(Adapter):
    """Stores chunks in Zenodo deposition description metadata."""

    def __init__(self, *, token: str = "", base_url: str = _API_BASE) -> None:
        self._token = token or os.getenv("ZENODO_TOKEN", "")
        self._base_url = base_url.rstrip("/")
        self._session = None
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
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
            max_chunk_bytes=10_000_000,
            persistent=True,
            ordered=False,
            rate_limit_per_min=30,
            tags={"requires": "aiohttp", "substrate": "zenodo"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        token = uuid.uuid4().hex[:16]
        manifest_id = _manifest_id_from_chunk(encoded_chunk)
        session = await self._get_session()
        payload = {
            "metadata": {
                "title": f"picard:{token}",
                "upload_type": "other",
                "description": encoded_chunk,
            }
        }
        async with session.post(f"{self._base_url}/deposit/depositions",
                                json=payload) as resp:
            resp.raise_for_status()
            data = await resp.json()
        dep_id = str(data["id"])
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "deposition_id": dep_id,
                                 "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        session = await self._get_session()
        async with session.get(
                f"{self._base_url}/deposit/depositions/{loc['deposition_id']}") as resp:
            resp.raise_for_status()
            data = await resp.json()
        chunk = data["metadata"]["description"]
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        try:
            session = await self._get_session()
            async with session.delete(
                    f"{self._base_url}/deposit/depositions/{loc['deposition_id']}") as resp:
                return resp.status in (204, 404)
        except Exception:
            return False

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        session = await self._get_session()
        refs: list[StoredChunkRef] = []
        page = 1
        while True:
            async with session.get(
                    f"{self._base_url}/deposit/depositions",
                    params={"size": 100, "page": page}) as resp:
                resp.raise_for_status()
                items = await resp.json()
            if not items:
                break
            for item in items:
                title = item.get("title", "") or (
                    item.get("metadata", {}).get("title", ""))
                if not title.startswith("picard:"):
                    continue
                token = title[len("picard:"):]
                dep_id = str(item["id"])
                chunk = self._reg.get(token, "")
                if not chunk:
                    try:
                        async with session.get(
                                f"{self._base_url}/deposit/depositions/{dep_id}") as r:
                            r.raise_for_status()
                            d = await r.json()
                        chunk = d["metadata"]["description"]
                    except Exception:
                        continue
                if _manifest_id_from_chunk(chunk) == manifest_id:
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token,
                                             "deposition_id": dep_id,
                                             "manifest": manifest_id}),
                    ))
            if len(items) < 100:
                break
            page += 1
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            session = await self._get_session()
            async with session.get(f"{self._base_url}/deposit/depositions",
                                   params={"size": 1}) as resp:
                return resp.status == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._session is not None:
            await self._session.close()
            self._session = None
