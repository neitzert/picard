"""crates.io package description adapter -- stores chunks in crate description fields.

Distinct from the crates_io_adapter (registry trap). This stores data in an owned crate.
Requires: aiohttp, crates.io API token, crate name ownership.
"""
from __future__ import annotations

import json
import uuid
from typing import Sequence

from picard.adapters.base import Adapter, AdapterProfile, StoredChunkRef

_NAME = "crates-description"
_BASE = "https://crates.io/api/v1"
_API_DOCS_URL  = "https://doc.rust-lang.org/cargo/"
_API_VERSION   = "v1"
_LAST_VERIFIED = "2026-11-01"
_API_DOCS_HASH = "sha256:255bffcf536c169f"
_AUTH_TYPE     = "none"


def _manifest_from_chunk(encoded_chunk: str) -> str:
    try:
        parts = encoded_chunk.split(":")
        if parts[0] == "PCHK" and len(parts) >= 3:
            return parts[2]
    except Exception:
        pass
    return ""


class CratesDescriptionAdapter(Adapter):

    def __init__(
        self,
        *,
        api_token: str = "",
        crate_name_prefix: str = "picard-chunk",
    ) -> None:
        self._token = api_token
        self._prefix = crate_name_prefix
        self._reg: dict[str, str] = {}

    def _headers(self) -> dict:
        return {
            "Authorization": self._token,
            "Content-Type": "application/json",
            "User-Agent": "picard-store/0.5.0",
        }

    def profile(self) -> AdapterProfile:
        return AdapterProfile(
            name=_NAME,
            max_chunk_bytes=512,
            persistent=True,
            ordered=False,
            rate_limit_per_min=5,
            tags={"substrate": "crates-io-description", "requires": "crates-io-token"},
        )

    async def write_chunk(self, encoded_chunk: str) -> StoredChunkRef:
        import aiohttp
        import struct
        import io as _io
        token = uuid.uuid4().hex[:12]
        manifest_id = _manifest_from_chunk(encoded_chunk)
        crate_name = f"{self._prefix}-{token}"
        version = "0.1.0"
        metadata = json.dumps({
            "name": crate_name,
            "vers": version,
            "deps": [],
            "features": {},
            "authors": ["picard"],
            "description": encoded_chunk,
            "documentation": None,
            "homepage": None,
            "readme": None,
            "readme_file": None,
            "keywords": ["picard", manifest_id],
            "categories": [],
            "license": "MIT",
            "license_file": None,
            "repository": None,
            "badges": {},
            "links": None,
        }).encode()
        crate_bytes = b""
        buf = _io.BytesIO()
        buf.write(struct.pack("<I", len(metadata)))
        buf.write(metadata)
        buf.write(struct.pack("<I", len(crate_bytes)))
        buf.write(crate_bytes)
        upload_data = buf.getvalue()
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.put(
                f"{_BASE}/crates/new",
                data=upload_data,
                headers={**self._headers(), "Content-Type": "application/octet-stream"},
            ) as resp:
                resp.raise_for_status()
        self._reg[token] = encoded_chunk
        return StoredChunkRef(
            adapter_name=_NAME,
            location=json.dumps({"token": token, "crate": crate_name,
                                  "version": version, "manifest": manifest_id}),
        )

    async def read_chunk(self, ref: StoredChunkRef) -> str:
        loc = json.loads(ref.location)
        token = loc["token"]
        if token in self._reg:
            return self._reg[token]
        import aiohttp
        crate_name = loc["crate"]
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.get(f"{_BASE}/crates/{crate_name}") as resp:
                resp.raise_for_status()
                data = await resp.json()
        chunk = (data.get("crate") or {}).get("description", "")
        if not chunk:
            raise KeyError(f"crates-description chunk not found: {token}")
        self._reg[token] = chunk
        return chunk

    async def delete_chunk(self, ref: StoredChunkRef) -> bool:
        loc = json.loads(ref.location)
        self._reg.pop(loc["token"], None)
        import aiohttp
        async with aiohttp.ClientSession(headers=self._headers()) as s:
            async with s.delete(
                f"{_BASE}/crates/{loc['crate']}/{loc['version']}/yank"
            ) as resp:
                return resp.status in (200, 204, 404)

    async def list_chunks(self, manifest_id: str) -> Sequence[StoredChunkRef]:
        if not self._token:
            return []
        import aiohttp
        refs = []
        try:
            async with aiohttp.ClientSession(headers=self._headers()) as s:
                async with s.get(
                    f"{_BASE}/crates?q={self._prefix}&per_page=100"
                ) as resp:
                    if resp.status != 200:
                        return []
                    data = await resp.json()
            for crate in data.get("crates", []):
                kws = crate.get("keywords") or []
                if manifest_id in kws:
                    crate_name = crate["id"]
                    token = crate_name.removeprefix(self._prefix + "-")
                    refs.append(StoredChunkRef(
                        adapter_name=_NAME,
                        location=json.dumps({"token": token, "crate": crate_name,
                                              "version": "0.1.0", "manifest": manifest_id}),
                    ))
        except Exception:
            pass
        return refs

    async def health_check(self) -> bool:
        if not self._token:
            return False
        try:
            import aiohttp
            async with aiohttp.ClientSession(headers=self._headers()) as s:
                async with s.get(f"{_BASE}/me") as resp:
                    return resp.status in (200, 403)
        except Exception:
            return False

    async def close(self) -> None:
        self._reg.clear()
