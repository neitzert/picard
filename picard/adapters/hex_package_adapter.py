"""Hex.pm package adapter -- stores chunks in Hex package description fields.

Requires: aiohttp, Hex.pm API key.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "hex-package"
_BASE = "https://hex.pm/api"
_API_DOCS_URL  = "https://hexdocs.pm/hex/api-reference.html"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:eb7368e4199af356"
_AUTH_TYPE     = "api-key"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class HexPackageAdapter(Adapter):

    def __init__(self, *, api_key: str = "", organization: str | None = None) -> None:
        self._api_key = api_key
        self._org = organization
        self._reg: dict[str, str] = {}

    def _pkg_base(self) -> str:
        if self._org:
            return f"{_BASE}/repos/{self._org}/packages"
        return f"{_BASE}/packages"

    def _headers(self) -> dict:
        return {
            "Authorization": self._api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=10,
            tags={"substrate": "hex-package-description", "requires": "hex-api-key"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        pkg_name = f"picard_{token}"
        payload = {
            "name": pkg_name,
            "description": encoded_chunk,
            "meta": {"description": encoded_chunk, "picard_manifest": manifest_id},
        }
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.post(self._pkg_base(), json=payload) as resp:
                resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "pkg_name": pkg_name, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.get(f"{self._pkg_base()}/{loc['pkg_name']}") as resp:
                resp.raise_for_status()
                data = await resp.json()
        chunk = (data.get("meta") or {}).get("description") or data.get("description", "")
        if not chunk:
            raise KeyError(f"hex-package chunk not found: {token}")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        import aiohttp
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.delete(f"{self._pkg_base()}/{loc['pkg_name']}") as resp:
                return resp.status in (204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        return list(
            StoredChunkRef(
                adapter_name=_NAME,
                location=json.dumps({"token": t, "pkg_name": f"picard_{t}",
                                      "manifest": manifest_id}),
            )
            for t, _ in self._reg.items()
        )

    async def health_check(self) -> bool:
        if not self._api_key:
            return False
        try:
            import aiohttp
            async with aiohttp.ClientSession(headers=self._headers()) as s:
                async with s.get(f"{_BASE}/users/me") as resp:
                    return resp.status in (200, 403)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
